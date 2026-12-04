"""Services métier de l'emploi du temps : contrôle d'une séance, publication, notifications."""

from django.db import transaction
from django.utils import timezone

from access_control.models import Enrollment
from access_control.permissions import Role
from authorization.models import UserRole

from .conflits import conflits_du_semestre, detecter_conflits
from .models import (
    EmploiDuTemps,
    JournalAction,
    Notification,
    NotificationType,
    Seance,
    StatutEmploiDuTemps,
    StatutSeance,
)
from .r13 import ResultatR13, verifier_disponibilite


class ConflitDetecte(Exception):
    def __init__(self, conflits: list[dict]):
        self.conflits = conflits
        super().__init__("Conflit détecté sur l'emploi du temps.")


class SalleIndisponible(Exception):
    def __init__(self, resultat: ResultatR13):
        self.resultat = resultat
        super().__init__(resultat.motif or "Salle indisponible.")


class EmploiDuTempsVerrouille(Exception):
    def __init__(self, message: str | None = None):
        super().__init__(
            message
            or "Emploi du temps publié et verrouillé : déposez une demande de "
            "rattrapage ou de remplacement."
        )


def emploi_du_temps_pour(semestre) -> EmploiDuTemps:
    emploi, _ = EmploiDuTemps.objects.get_or_create(semestre=semestre)
    return emploi


def journaliser(user, action, cible_type="", cible_id=None, **details):
    return JournalAction.objects.create(
        utilisateur=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        cible_type=cible_type,
        cible_id=cible_id,
        details=details,
    )


def verifier_seance(candidat: Seance, exclure_pk=None) -> ResultatR13:
    """E-02 puis E-03 : refuse (exception) tout conflit ou salle indisponible."""
    conflits = detecter_conflits(candidat, exclure_pk=exclure_pk)
    if conflits:
        raise ConflitDetecte(conflits)
    resultat = verifier_disponibilite(
        candidat.salle, candidat.jour, candidat.creneau, candidat.date_ponctuelle
    )
    if not resultat.disponible:
        raise SalleIndisponible(resultat)
    return resultat


@transaction.atomic
def enregistrer_seance(candidat: Seance, user, action="CREATION") -> Seance:
    """Contrôle puis sauvegarde d'une séance (création ou modification)."""
    verifier = verifier_seance(candidat, exclure_pk=candidat.pk or None)
    candidat.save()
    journaliser(
        user,
        action,
        "seance",
        candidat.pk,
        module=candidat.module.code,
        jour=candidat.get_jour_display(),
        creneau=str(candidat.creneau),
        source_r13=verifier.source,
    )
    return candidat


def destinataires_seance(seance: Seance) -> set:
    """Enseignant + étudiants concernés par la séance (groupe, ou module pour un CM)."""
    utilisateurs = {seance.enseignant_id}
    inscriptions = Enrollment.objects.filter(groupe__module=seance.module)
    if seance.groupe_id:
        inscriptions = inscriptions.filter(groupe_id=seance.groupe_id)
    utilisateurs.update(inscriptions.values_list("etudiant_id", flat=True))
    return {identifiant for identifiant in utilisateurs if identifiant}


def notifier(utilisateurs, titre, message, type=NotificationType.INFO, seance=None) -> list:
    """Notification EDT + miroir dans la boite de reception unifiee (P1).

    La cloche de navigation lit ``notifications.Notification`` : on y copie
    chaque message pour que la publication de l'emploi du temps, les demandes
    et les decisions apparaissent au meme endroit que les alertes de presence.
    """
    from notifications.models import Notification as NotificationP1
    from notifications.services import notify as notify_p1

    destinataires = set(utilisateurs or [])
    if not destinataires:
        return []
    crees = Notification.objects.bulk_create(
        [
            Notification(
                utilisateur_id=identifiant,
                titre=titre,
                message=message,
                type=type,
                seance=seance,
            )
            for identifiant in destinataires
        ]
    )
    niveau = (
        NotificationP1.Level.WARNING
        if type == NotificationType.DEMANDE
        else NotificationP1.Level.INFO
    )
    from django.contrib.auth import get_user_model

    destinataires_objets = get_user_model().objects.filter(
        pk__in={notification.utilisateur_id for notification in crees}
    )
    for destinataire in destinataires_objets:
        notify_p1(
            recipient=destinataire,
            title=titre,
            message=message,
            category=NotificationP1.Category.ACADEMIQUE,
            level=niveau,
            target_type="seance" if seance is not None else "emploi_du_temps",
            target_id=str(seance.pk) if seance is not None else "",
        )
    return crees


def destinataires_par_role(role: str) -> set:
    return set(
        UserRole.objects.filter(role__code=role, is_active=True).values_list("user_id", flat=True)
    )


def destinataires_departement() -> set:
    return destinataires_par_role(Role.N1) | destinataires_par_role(Role.N2)


def notifier_publication(semestre, seances) -> int:
    """W1 étape 3 : prévenir les étudiants et enseignants concernés par la publication."""
    destinataires = set()
    for seance in seances:
        destinataires |= destinataires_seance(seance)
    crees = notifier(
        destinataires,
        "Emploi du temps publié",
        (
            f"L'emploi du temps du {semestre} est publié. Consultez votre vue "
            "personnalisée pour voir vos séances."
        ),
        type=NotificationType.EMPLOI_DU_TEMPS,
    )
    return len(crees)


@transaction.atomic
def valider_emploi_du_temps(semestre, user) -> EmploiDuTemps:
    emploi = emploi_du_temps_pour(semestre)
    if emploi.verrouille:
        raise EmploiDuTempsVerrouille("Emploi du temps déjà validé et publié.")

    conflits = conflits_du_semestre(semestre)
    if conflits:
        raise ConflitDetecte(conflits)
    if not Seance.objects.filter(semestre=semestre).exists():
        raise ValueError("Aucune séance à valider pour ce semestre.")

    emploi.statut = StatutEmploiDuTemps.VALIDEE
    emploi.valide_par = user
    emploi.valide_le = timezone.now()
    emploi.save(update_fields=["statut", "valide_par", "valide_le", "updated_at"])
    journaliser(user, "VALIDATION", "emploi_du_temps", emploi.pk, semestre=str(semestre))
    return emploi


@transaction.atomic
def publier_emploi_du_temps(semestre, user) -> EmploiDuTemps:
    """W1 étapes 2-3 : publication, verrouillage et notification."""
    emploi = emploi_du_temps_pour(semestre)
    if emploi.verrouille or emploi.statut == StatutEmploiDuTemps.PUBLIEE:
        raise EmploiDuTempsVerrouille("Emploi du temps déjà publié.")
    if emploi.statut != StatutEmploiDuTemps.VALIDEE:
        raise ValueError("L'emploi du temps doit être validé par le N1 avant publication.")

    conflits = conflits_du_semestre(semestre)
    if conflits:
        raise ConflitDetecte(conflits)

    seances = list(Seance.objects.filter(semestre=semestre).select_related("module", "groupe"))
    Seance.objects.filter(semestre=semestre, statut=StatutSeance.BROUILLON).update(
        statut=StatutSeance.PUBLIEE
    )
    emploi.statut = StatutEmploiDuTemps.PUBLIEE
    emploi.verrouille = True
    emploi.publie_par = user
    emploi.publie_le = timezone.now()
    emploi.save(
        update_fields=["statut", "verrouille", "publie_par", "publie_le", "updated_at"]
    )

    journaliser(user, "PUBLICATION", "emploi_du_temps", emploi.pk, seances=len(seances))
    notifier_publication(semestre, seances)
    return emploi


