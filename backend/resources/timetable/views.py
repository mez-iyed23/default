"""API REST du module M1 — emploi du temps (schedule).

Routes montées sous ``/api/v1/`` (contrat frontend) et ``/api/v1/timetable/``
pour les alias. Toutes les vues appliquent le RBAC côté serveur.
"""

from datetime import date, datetime, timedelta

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from access_control.models import Enrollment, Role
from access_control.permissions import roles_utilisateur

from .conflits import bornes_semaine, conflits_du_semestre
from .models import (
    Creneau,
    DemandeModification,
    EmploiDuTemps,
    JournalAction,
    Notification,
    Salle,
    Seance,
    Semestre,
    StatutDemande,
    StatutSeance,
    TypeDemande,
)
from .permissions import (
    est_n1,
    est_staff,
    verifier_consultation,
    verifier_gestion,
)
from .r13 import disponibilite_locale
from .serializers import (
    CreneauSerializer,
    DemandeModificationEcritureSerializer,
    DemandeModificationSerializer,
    EmploiDuTempsSerializer,
    JournalActionSerializer,
    NotificationSerializer,
    SalleSerializer,
    SeanceEcritureSerializer,
    SeanceSerializer,
    SemestreSerializer,
)
from .services import (
    ConflitDetecte,
    EmploiDuTempsVerrouille,
    SalleIndisponible,
    destinataires_par_role,
    destinataires_seance,
    emploi_du_temps_pour,
    enregistrer_seance,
    journaliser,
    notifier,
    publier_emploi_du_temps,
    valider_emploi_du_temps,
)


# --------------------------------------------------------------------------- #
# Aides                                                                       #
# --------------------------------------------------------------------------- #


def semestre_courant() -> Semestre:
    aujourd_hui = timezone.localdate()
    semestre = (
        Semestre.objects.filter(date_debut__lte=aujourd_hui, date_fin__gte=aujourd_hui)
        .order_by("-date_debut")
        .first()
    )
    return semestre or Semestre.objects.order_by("-date_debut").first()


def semestre_depuis_requete(request) -> Semestre:
    identifiant = request.query_params.get("semestre") or request.data.get("semestre")
    if identifiant in (None, ""):
        semestre = semestre_courant()
        if semestre is None:
            raise ValidationError({"semestre": "Aucun semestre n'est configuré."})
        return semestre
    try:
        return Semestre.objects.get(pk=identifiant)
    except (Semestre.DoesNotExist, ValueError, TypeError):
        raise ValidationError({"semestre": "Semestre inconnu."})


def queryset_visible(user):
    """Séances que le profil a le droit de voir (E-04)."""
    qs = Seance.objects.select_related(
        "semestre", "module", "groupe", "enseignant", "salle", "creneau"
    )
    if est_staff(user):
        return qs
    roles = roles_utilisateur(user)
    if roles & {Role.A3, Role.N1, Role.N2, Role.N3}:
        return qs

    conditions = None
    if Role.ETUDIANT in roles:
        inscriptions = Enrollment.objects.filter(etudiant=user)
        conditions = Q(groupe_id__in=inscriptions.values_list("groupe_id", flat=True)) | Q(
            groupe__isnull=True,
            module_id__in=inscriptions.values_list("groupe__module_id", flat=True),
        )
    if Role.ENSEIGNANT in roles:
        condition_enseignant = Q(enseignant=user)
        conditions = (
            condition_enseignant if conditions is None else conditions | condition_enseignant
        )
    if conditions is None:
        return qs.none()
    return qs.filter(conditions)


def contexte_serialisation(request, semaine=None) -> dict:
    return {"request": request, "semaine": semaine}


def erreur_conflit(conflits: list[dict], complement: str = "") -> Response:
    message = "Enregistrement refusé : conflit détecté sur l'emploi du temps."
    if complement:
        message = f"{message} {complement}"
    return Response(
        {"detail": message, "conflits": conflits},
        status=status.HTTP_409_CONFLICT,
    )


def verifier_non_verrouille(semestre):
    emploi = emploi_du_temps_pour(semestre)
    if emploi.verrouille:
        raise EmploiDuTempsVerrouille()
    return emploi


def reponse_verrouille(exception: EmploiDuTempsVerrouille) -> Response:
    return Response({"detail": str(exception)}, status=status.HTTP_423_LOCKED)


# --------------------------------------------------------------------------- #
# Référentiels                                                                #
# --------------------------------------------------------------------------- #


class SemestreListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        semestres = Semestre.objects.select_related("emploi_du_temps").order_by("-date_debut")
        return Response(SemestreSerializer(semestres, many=True, context={"request": request}).data)


class CreneauListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        return Response(CreneauSerializer(Creneau.objects.all(), many=True).data)


class SalleListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        salles = Salle.objects.all()
        statut_salle = request.query_params.get("statut")
        if statut_salle:
            salles = salles.filter(statut__iexact=statut_salle.strip())
        return Response(SalleSerializer(salles, many=True).data)


# --------------------------------------------------------------------------- #
# Séances                                                                     #
# --------------------------------------------------------------------------- #


class SeanceListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        semestre = semestre_depuis_requete(request)

        semaine = None
        parametre_semaine = request.query_params.get("semaine")
        if parametre_semaine:
            try:
                reference = date.fromisoformat(parametre_semaine)
            except ValueError:
                raise ValidationError(
                    {"semaine": "Format attendu : AAAA-MM-JJ (une date de la semaine)."}
                )
            semaine = bornes_semaine(reference)

        seances = queryset_visible(request.user).filter(semestre=semestre)
        for parametre, champ in (
            ("module", "module_id"),
            ("groupe", "groupe_id"),
            ("salle", "salle_id"),
            ("creneau", "creneau_id"),
        ):
            valeur = request.query_params.get(parametre)
            if valeur:
                seances = seances.filter(**{champ: valeur})

        type_seance = request.query_params.get("type")
        if type_seance:
            seances = seances.filter(type__iexact=type_seance.strip())

        if est_n1(request.user) or est_staff(request.user):
            enseignant = request.query_params.get("enseignant")
            if enseignant:
                seances = seances.filter(enseignant_id=enseignant)

        resultat = list(seances.order_by("jour", "creneau__ordre", "module__code"))
        if semaine:
            lundi, dimanche = semaine
            retenues = []
            for seance in resultat:
                if seance.date_ponctuelle is not None:
                    if lundi <= seance.date_ponctuelle <= dimanche:
                        retenues.append(seance)
                    continue
                occurrence = lundi + timedelta(days=seance.jour)
                if (
                    lundi <= occurrence <= dimanche
                    and seance.semestre.date_debut <= occurrence <= seance.semestre.date_fin
                ):
                    retenues.append(seance)
            resultat = retenues

        return Response(
            SeanceSerializer(resultat, many=True, context=contexte_serialisation(request, semaine)).data
        )

    def post(self, request):
        verifier_gestion(request.user)
        serializer = SeanceEcritureSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data
        semestre = donnees["semestre"]

        try:
            verifier_non_verrouille(semestre)
        except EmploiDuTempsVerrouille as exception:
            return reponse_verrouille(exception)

        candidat = Seance(
            **donnees,
            statut=StatutSeance.BROUILLON,
            created_by=request.user,
        )
        try:
            enregistrer_seance(candidat, request.user)
        except ConflitDetecte as exception:
            return erreur_conflit(exception.conflits)
        except SalleIndisponible as exception:
            conflits = [
                {
                    "ressource": "salle",
                    "message": exception.resultat.motif,
                    "salle": candidat.salle.code,
                }
            ]
            return erreur_conflit(conflits, exception.resultat.motif)

        candidat.refresh_from_db()
        return Response(
            SeanceSerializer(candidat, context=contexte_serialisation(request)).data,
            status=status.HTTP_201_CREATED,
        )


class SeanceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        verifier_consultation(request.user)
        seance = get_object_or_404(queryset_visible(request.user), pk=pk)
        return Response(
            SeanceSerializer(seance, context=contexte_serialisation(request)).data
        )

    def patch(self, request, pk):
        return self._modifier(request, pk, partiel=True)

    def put(self, request, pk):
        return self._modifier(request, pk, partiel=False)

    def _modifier(self, request, pk, partiel):
        verifier_gestion(request.user)
        seance = get_object_or_404(Seance.objects.select_related("semestre"), pk=pk)
        try:
            verifier_non_verrouille(seance.semestre)
        except EmploiDuTempsVerrouille as exception:
            return reponse_verrouille(exception)

        serializer = SeanceEcritureSerializer(seance, data=request.data, partial=partiel)
        serializer.is_valid(raise_exception=True)
        for champ, valeur in serializer.validated_data.items():
            setattr(seance, champ, valeur)

        try:
            enregistrer_seance(seance, request.user, action="MODIFICATION")
        except ConflitDetecte as exception:
            return erreur_conflit(exception.conflits)
        except SalleIndisponible as exception:
            return erreur_conflit(
                [{"ressource": "salle", "message": exception.resultat.motif}],
                exception.resultat.motif,
            )

        seance.refresh_from_db()
        return Response(
            SeanceSerializer(seance, context=contexte_serialisation(request)).data
        )

    def delete(self, request, pk):
        verifier_gestion(request.user)
        seance = get_object_or_404(Seance.objects.select_related("semestre"), pk=pk)
        try:
            verifier_non_verrouille(seance.semestre)
        except EmploiDuTempsVerrouille as exception:
            return reponse_verrouille(exception)

        identifiant = seance.pk
        journaliser(
            request.user,
            "SUPPRESSION",
            "seance",
            identifiant,
            module=seance.module.code,
            jour=seance.get_jour_display(),
        )
        seance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- #
# État, validation et publication de l'emploi du temps (W1)                   #
# --------------------------------------------------------------------------- #


class EmploiDuTempsDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        semestre = semestre_depuis_requete(request)
        emploi = emploi_du_temps_pour(semestre)
        return Response(
            EmploiDuTempsSerializer(
                emploi, context=contexte_serialisation(request)
            ).data
        )


class EmploiDuTempsValiderView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        verifier_gestion(request.user)
        semestre = semestre_depuis_requete(request)
        try:
            emploi = valider_emploi_du_temps(semestre, request.user)
        except ConflitDetecte as exception:
            return erreur_conflit(exception.conflits, "Validation impossible.")
        except EmploiDuTempsVerrouille as exception:
            return reponse_verrouille(exception)
        except ValueError as exception:
            return Response({"detail": str(exception)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            EmploiDuTempsSerializer(emploi, context=contexte_serialisation(request)).data
        )


class EmploiDuTempsPublierView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        verifier_gestion(request.user)
        semestre = semestre_depuis_requete(request)
        try:
            emploi = publier_emploi_du_temps(semestre, request.user)
        except ConflitDetecte as exception:
            return erreur_conflit(exception.conflits, "Publication impossible.")
        except EmploiDuTempsVerrouille as exception:
            return reponse_verrouille(exception)
        except ValueError as exception:
            return Response({"detail": str(exception)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            EmploiDuTempsSerializer(emploi, context=contexte_serialisation(request)).data
        )


class ConflitListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        semestre = semestre_depuis_requete(request)
        return Response(conflits_du_semestre(semestre))


class JournalListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_gestion(request.user)
        actions = JournalAction.objects.select_related("utilisateur")[:200]
        return Response(JournalActionSerializer(actions, many=True).data)


# --------------------------------------------------------------------------- #
# Demandes de modification (E-06 / E-08)                                      #
# --------------------------------------------------------------------------- #


class DemandeListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        verifier_consultation(request.user)
        demandes = DemandeModification.objects.select_related(
            "seance", "seance__module", "demandeur", "decide_par", "creneau_propose"
        )
        if not (est_n1(request.user) or est_staff(request.user)):
            demandes = demandes.filter(
                Q(demandeur=request.user) | Q(seance__enseignant=request.user)
            )
        return Response(
            DemandeModificationSerializer(demandes, many=True, context={"request": request}).data
        )

    def post(self, request):
        verifier_consultation(request.user)
        serializer = DemandeModificationEcritureSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        seance = serializer.validated_data["seance"]

        autorise = (
            est_n1(request.user)
            or est_staff(request.user)
            or seance.enseignant_id == request.user.pk
        )
        if not autorise:
            raise PermissionDenied(
                "Accès refusé : une demande ne peut être déposée que par l'enseignant "
                "de la séance ou par le département (N1)."
            )

        demande = serializer.save(demandeur=request.user)
        journaliser(
            request.user,
            "DEMANDE",
            "demande_modification",
            demande.pk,
            type=demande.type,
            seance=seance.pk,
        )
        destinataires = destinataires_par_role(Role.N1) | destinataires_seance(seance)
        notifier(
            destinataires,
            f"Demande de {demande.get_type_display().lower()}",
            f"{demande.demandeur.get_full_name() or demande.demandeur.username} a déposé une "
            f"demande pour « {seance} » : {demande.motif}",
            seance=seance,
        )
        return Response(
            DemandeModificationSerializer(demande, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class DemandeDecisionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        verifier_gestion(request.user)
        demande = get_object_or_404(
            DemandeModification.objects.select_related("seance", "seance__module"), pk=pk
        )
        if demande.statut != StatutDemande.EN_ATTENTE:
            return Response(
                {"detail": "Cette demande a déjà été traitée."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        decision = str(request.data.get("decision", "")).strip().upper()
        if decision not in {"ACCEPTER", "REFUSER"}:
            raise ValidationError({"decision": "Valeurs attendues : ACCEPTER ou REFUSER."})
        commentaire = str(request.data.get("commentaire", "")).strip()

        # Le département peut fixer/ajuster le créneau de report au moment de la décision.
        champs_proposes = []
        if request.data.get("date_proposee"):
            try:
                demande.date_proposee = date.fromisoformat(str(request.data["date_proposee"]))
            except ValueError:
                raise ValidationError({"date_proposee": "Format attendu : AAAA-MM-JJ."})
            champs_proposes.append("date_proposee")
        if request.data.get("creneau_propose"):
            creneau = Creneau.objects.filter(pk=request.data["creneau_propose"]).first()
            if creneau is None:
                raise ValidationError({"creneau_propose": "Créneau inconnu."})
            demande.creneau_propose = creneau
            champs_proposes.append("creneau_propose")
        if request.data.get("salle_proposee"):
            salle = Salle.objects.filter(pk=request.data["salle_proposee"]).first()
            if salle is None:
                raise ValidationError({"salle_proposee": "Salle inconnue."})
            demande.salle_proposee = salle
            champs_proposes.append("salle_proposee")
        if champs_proposes:
            demande.save(update_fields=[*champs_proposes, "updated_at"])

        if decision == "REFUSER":
            demande.statut = StatutDemande.REFUSEE
            demande.decide_par = request.user
            demande.decide_le = timezone.now()
            demande.commentaire_decision = commentaire
            demande.save(
                update_fields=["statut", "decide_par", "decide_le", "commentaire_decision", "updated_at"]
            )
            journaliser(request.user, "REFUS_DEMANDE", "demande_modification", demande.pk)
            notifier(
                {demande.demandeur_id},
                "Demande refusée",
                f"Votre demande pour « {demande.seance} » a été refusée. {commentaire}".strip(),
                seance=demande.seance,
            )
            return Response(
                DemandeModificationSerializer(demande, context={"request": request}).data
            )

        if not demande.date_proposee or not demande.creneau_propose:
            if demande.type != TypeDemande.ABSENCE:
                raise ValidationError(
                    {"detail": "Date et créneau proposés obligatoires pour accepter la demande."}
                )
            # Absence sans créneau de report : enregistrée, séance à replanifier (W4).
            demande.statut = StatutDemande.ACCEPTEE
            demande.decide_par = request.user
            demande.decide_le = timezone.now()
            demande.commentaire_decision = commentaire
            demande.save(
                update_fields=[
                    "statut", "decide_par", "decide_le", "commentaire_decision", "updated_at"
                ]
            )
            journaliser(
                request.user, "ACCEPTATION_DEMANDE", "demande_modification", demande.pk
            )
            notifier(
                {demande.demandeur_id} | destinataires_seance(demande.seance),
                "Absence enregistrée",
                f"L'absence sur « {demande.seance} » est enregistrée. "
                "La séance reste à replanifier avec le département.",
                seance=demande.seance,
            )
            return Response(
                DemandeModificationSerializer(demande, context={"request": request}).data
            )

        seance_origine = demande.seance
        nouvelle = Seance(
            semestre=seance_origine.semestre,
            module=seance_origine.module,
            type=seance_origine.type,
            groupe=seance_origine.groupe,
            enseignant=seance_origine.enseignant,
            salle=demande.salle_proposee or seance_origine.salle,
            creneau=demande.creneau_propose,
            date_ponctuelle=demande.date_proposee,
            statut=StatutSeance.RATTRAPAGE,
            created_by=request.user,
        )
        try:
            enregistrer_seance(nouvelle, request.user, action="RATTRAPAGE")
        except ConflitDetecte as exception:
            return erreur_conflit(exception.conflits, "La séance proposée est en conflit.")
        except SalleIndisponible as exception:
            return erreur_conflit(
                [{"ressource": "salle", "message": exception.resultat.motif}],
                exception.resultat.motif,
            )

        demande.statut = StatutDemande.ACCEPTEE
        demande.decide_par = request.user
        demande.decide_le = timezone.now()
        demande.commentaire_decision = commentaire
        demande.seance_creee = nouvelle
        demande.save(
            update_fields=[
                "statut",
                "decide_par",
                "decide_le",
                "commentaire_decision",
                "seance_creee",
                "updated_at",
            ]
        )
        journaliser(
            request.user, "ACCEPTATION_DEMANDE", "demande_modification", demande.pk,
            seance_creee=nouvelle.pk,
        )

        notifier(
            {demande.demandeur_id} | destinataires_seance(nouvelle),
            "Séance de rattrapage confirmée",
            f"« {nouvelle} » est confirmée le {nouvelle.date_ponctuelle:%d/%m/%Y} "
            f"({nouvelle.creneau}) en {nouvelle.salle.code}.",
            seance=nouvelle,
        )
        return Response(
            DemandeModificationSerializer(demande, context={"request": request}).data
        )


# --------------------------------------------------------------------------- #
# Notifications in-app                                                        #
# --------------------------------------------------------------------------- #


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = Notification.objects.filter(utilisateur=request.user)
        if str(request.query_params.get("non_lues", "")).lower() in {"true", "1"}:
            notifications = notifications.filter(lu=False)
        return Response(NotificationSerializer(notifications[:100], many=True).data)


class NotificationLueView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, utilisateur=request.user)
        if not notification.lu:
            notification.lu = True
            notification.lu_le = timezone.now()
            notification.save(update_fields=["lu", "lu_le", "updated_at"])
        return Response(NotificationSerializer(notification).data)


# --------------------------------------------------------------------------- #
# Mock R13 (simulation du service externe, E-03)                              #
# --------------------------------------------------------------------------- #


class R13MockDisponibiliteView(APIView):
    """Mock R13 public : GET /api/v1/mock/r13/salles/<code>/disponibilite/."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, code):
        salle = Salle.objects.filter(code__iexact=code.strip()).first()
        if salle is None:
            return Response({"detail": "Salle inconnue du référentiel R13."}, status=404)
        creneau = None
        identifiant_creneau = request.query_params.get("creneau")
        if identifiant_creneau:
            creneau = Creneau.objects.filter(pk=identifiant_creneau).first()
        if creneau is None:
            creneau = Creneau.objects.order_by("ordre").first()
        resultat = disponibilite_locale(salle, None, creneau)
        return Response(
            {
                "salle": salle.code,
                "disponible": resultat.disponible,
                "motif": resultat.motif,
                "source": "mock-r13",
                "horodatage": datetime.now().isoformat(),
            }
        )
