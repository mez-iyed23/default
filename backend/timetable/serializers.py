"""Sérialiseurs du module emploi du temps."""

from datetime import timedelta

from rest_framework import serializers

from access_control.models import ModuleGroup

from .models import (
    Creneau,
    DemandeModification,
    EmploiDuTemps,
    JournalAction,
    Notification,
    Salle,
    Seance,
    Semestre,
)


class SemestreSerializer(serializers.ModelSerializer):
    statut_publication = serializers.SerializerMethodField()

    class Meta:
        model = Semestre
        fields = (
            "id",
            "code",
            "libelle",
            "annee_universitaire",
            "date_debut",
            "date_fin",
            "statut_publication",
        )

    def get_statut_publication(self, semestre):
        emploi = getattr(semestre, "emploi_du_temps", None)
        return emploi.statut if emploi else "BROUILLON"


class CreneauSerializer(serializers.ModelSerializer):
    libelle = serializers.SerializerMethodField()

    class Meta:
        model = Creneau
        fields = ("id", "ordre", "heure_debut", "heure_fin", "libelle")

    def get_libelle(self, creneau):
        return f"{creneau.heure_debut:%H:%M} – {creneau.heure_fin:%H:%M}"


class SalleSerializer(serializers.ModelSerializer):
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)

    class Meta:
        model = Salle
        fields = ("id", "code", "batiment", "capacite", "equipement", "statut", "statut_libelle")


class SeanceSerializer(serializers.ModelSerializer):
    module_code = serializers.CharField(source="module.code", read_only=True)
    module_nom = serializers.CharField(source="module.nom", read_only=True)
    groupe_nom = serializers.SerializerMethodField()
    enseignant_nom = serializers.SerializerMethodField()
    salle_code = serializers.CharField(source="salle.code", read_only=True)
    salle_batiment = serializers.CharField(source="salle.batiment", read_only=True)
    creneau_ordre = serializers.IntegerField(source="creneau.ordre", read_only=True)
    heure_debut = serializers.TimeField(source="creneau.heure_debut", read_only=True)
    heure_fin = serializers.TimeField(source="creneau.heure_fin", read_only=True)
    jour_libelle = serializers.CharField(source="get_jour_display", read_only=True)
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    semestre_code = serializers.CharField(source="semestre.code", read_only=True)
    verrouillee = serializers.SerializerMethodField()
    dates_occurrence = serializers.SerializerMethodField()

    class Meta:
        model = Seance
        fields = (
            "id",
            "semestre",
            "semestre_code",
            "module",
            "module_code",
            "module_nom",
            "type",
            "type_libelle",
            "groupe",
            "groupe_nom",
            "enseignant",
            "enseignant_nom",
            "salle",
            "salle_code",
            "salle_batiment",
            "jour",
            "jour_libelle",
            "creneau",
            "creneau_ordre",
            "heure_debut",
            "heure_fin",
            "date_ponctuelle",
            "statut",
            "statut_libelle",
            "verrouillee",
            "dates_occurrence",
            "created_at",
            "updated_at",
        )

    def get_groupe_nom(self, seance):
        return str(seance.groupe) if seance.groupe_id else None

    def get_enseignant_nom(self, seance):
        return seance.enseignant.get_full_name() or seance.enseignant.username

    def get_verrouillee(self, seance):
        emploi = getattr(seance.semestre, "emploi_du_temps", None)
        return bool(emploi and emploi.verrouille)

    def get_dates_occurrence(self, seance):
        """Dates concrètes de la séance dans la semaine demandée (vue semaine, E-05)."""
        bornes = self.context.get("semaine")
        if not bornes:
            return []
        lundi, dimanche = bornes
        if seance.date_ponctuelle:
            return (
                [seance.date_ponctuelle.isoformat()]
                if lundi <= seance.date_ponctuelle <= dimanche
                else []
            )
        date = lundi + timedelta(days=seance.jour)
        if lundi <= date <= dimanche and (
            seance.semestre.date_debut <= date <= seance.semestre.date_fin
        ):
            return [date.isoformat()]
        return []


class SeanceEcritureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seance
        fields = (
            "id",
            "semestre",
            "module",
            "type",
            "groupe",
            "enseignant",
            "salle",
            "jour",
            "creneau",
            "date_ponctuelle",
        )

    def validate(self, donnees):
        module = donnees.get("module") or getattr(self.instance, "module", None)
        groupe: ModuleGroup | None = donnees.get(
            "groupe", getattr(self.instance, "groupe", None)
        )
        if groupe and module and groupe.module_id != module.pk:
            raise serializers.ValidationError(
                {"groupe": "Le groupe doit appartenir au module choisi."}
            )
        semestre = donnees.get("semestre") or getattr(self.instance, "semestre", None)
        date_ponctuelle = donnees.get(
            "date_ponctuelle", getattr(self.instance, "date_ponctuelle", None)
        )
        if semestre and date_ponctuelle:
            if not (semestre.date_debut <= date_ponctuelle <= semestre.date_fin):
                raise serializers.ValidationError(
                    {"date_ponctuelle": "La date doit tomber dans le semestre choisi."}
                )
        return donnees


class EmploiDuTempsSerializer(serializers.ModelSerializer):
    semestre_code = serializers.CharField(source="semestre.code", read_only=True)
    semestre_libelle = serializers.CharField(source="semestre.libelle", read_only=True)
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    valide_par_nom = serializers.SerializerMethodField()
    publie_par_nom = serializers.SerializerMethodField()
    nombre_seances = serializers.SerializerMethodField()
    conflits = serializers.SerializerMethodField()
    historique = serializers.SerializerMethodField()

    class Meta:
        model = EmploiDuTemps
        fields = (
            "id",
            "semestre",
            "semestre_code",
            "semestre_libelle",
            "statut",
            "statut_libelle",
            "verrouille",
            "valide_par_nom",
            "valide_le",
            "publie_par_nom",
            "publie_le",
            "nombre_seances",
            "conflits",
            "historique",
        )

    def get_valide_par_nom(self, emploi):
        return _nom(emploi.valide_par)

    def get_publie_par_nom(self, emploi):
        return _nom(emploi.publie_par)

    def get_nombre_seances(self, emploi):
        return emploi.semestre.seances.count()

    def get_conflits(self, emploi):
        return conflits_du_semestre_cache(emploi.semestre)

    def get_historique(self, emploi) -> list[dict]:
        """W1 : chronologie horodatee Brouillon → Validé & Publié → Verrouillé."""
        etapes = [
            {
                "etape": "BROUILLON",
                "libelle": "Brouillon",
                "horodatage": emploi.created_at,
                "acteur": _nom(emploi.valide_par if emploi.valide_par_id else None),
                "fait": True,
            },
            {
                "etape": "VALIDEE",
                "libelle": "Validé & Publié",
                "horodatage": emploi.publie_le or emploi.valide_le,
                "acteur": _nom(emploi.publie_par or emploi.valide_par),
                "fait": emploi.statut in ("VALIDEE", "PUBLIEE"),
            },
            {
                "etape": "VERROUILLE",
                "libelle": "Verrouillé",
                "horodatage": emploi.publie_le if emploi.verrouille else None,
                "acteur": _nom(emploi.publie_par),
                "fait": bool(emploi.verrouille),
            },
        ]
        return etapes


def _nom(user):
    if user is None:
        return None
    return user.get_full_name() or user.username


def conflits_du_semestre_cache(semestre):
    from .conflits import conflits_du_semestre

    return conflits_du_semestre(semestre)


class DemandeModificationSerializer(serializers.ModelSerializer):
    seance_libelle = serializers.SerializerMethodField()
    demandeur_nom = serializers.SerializerMethodField()
    statut_libelle = serializers.CharField(source="get_statut_display", read_only=True)
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)
    decide_par_nom = serializers.SerializerMethodField()

    class Meta:
        model = DemandeModification
        fields = (
            "id",
            "seance",
            "seance_libelle",
            "demandeur",
            "demandeur_nom",
            "type",
            "type_libelle",
            "motif",
            "date_proposee",
            "creneau_propose",
            "salle_proposee",
            "statut",
            "statut_libelle",
            "decide_par_nom",
            "decide_le",
            "commentaire_decision",
            "seance_creee",
            "created_at",
        )
        read_only_fields = (
            "demandeur",
            "statut",
            "decide_par_nom",
            "decide_le",
            "commentaire_decision",
            "seance_creee",
        )

    def get_seance_libelle(self, demande):
        return str(demande.seance)

    def get_demandeur_nom(self, demande):
        return _nom(demande.demandeur)

    def get_decide_par_nom(self, demande):
        return _nom(demande.decide_par)


class DemandeModificationEcritureSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemandeModification
        fields = (
            "id",
            "seance",
            "type",
            "motif",
            "date_proposee",
            "creneau_propose",
            "salle_proposee",
        )

    def validate(self, donnees):
        type_demande = donnees.get("type")
        if type_demande in ("RATTRAPAGE", "REMPLACEMENT"):
            if not donnees.get("date_proposee") or not donnees.get("creneau_propose"):
                raise serializers.ValidationError(
                    "Une date et un créneau sont obligatoires pour ce type de demande."
                )
        return donnees


class NotificationSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source="get_type_display", read_only=True)

    class Meta:
        model = Notification
        fields = ("id", "titre", "message", "type", "type_libelle", "seance", "lu", "lu_le", "created_at")


class JournalActionSerializer(serializers.ModelSerializer):
    utilisateur_nom = serializers.SerializerMethodField()

    class Meta:
        model = JournalAction
        fields = ("id", "utilisateur_nom", "action", "cible_type", "cible_id", "details", "created_at")

    def get_utilisateur_nom(self, action):
        return _nom(action.utilisateur)


__all__ = [
    "CreneauSerializer",
    "DemandeModificationEcritureSerializer",
    "DemandeModificationSerializer",
    "EmploiDuTempsSerializer",
    "JournalActionSerializer",
    "NotificationSerializer",
    "SalleSerializer",
    "SeanceEcritureSerializer",
    "SeanceSerializer",
    "SemestreSerializer",
]
