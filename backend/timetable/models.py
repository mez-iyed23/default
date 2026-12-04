"""Modèle de données du module M1 — emploi du temps (schedule).

Entités : Semestre, EmploiDuTemps (état de publication), Créneau, Salle,
Séance, DemandeModification, Notification et JournalAction (traçabilité).

Aucune note n'est stockée ici : les résultats restent exclusivement sur PROGRES.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from academic_structure.models import Module

from access_control.models import ModuleGroup
from organization.models import TimeStampedModel


class Semestre(TimeStampedModel):
    """Période de planification (S1, S2) d'une année universitaire."""

    code = models.CharField("code", max_length=10)
    libelle = models.CharField("libellé", max_length=150)
    annee_universitaire = models.CharField("année universitaire", max_length=20)
    date_debut = models.DateField("début")
    date_fin = models.DateField("fin")

    class Meta:
        ordering = ("-date_debut", "code")
        constraints = [
            models.UniqueConstraint(
                fields=("code", "annee_universitaire"),
                name="unique_semestre_par_annee",
            )
        ]
        verbose_name = "semestre"
        verbose_name_plural = "semestres"

    def __str__(self):
        return f"{self.libelle} ({self.annee_universitaire})"

    def clean(self):
        if self.date_debut and self.date_fin and self.date_debut > self.date_fin:
            raise ValidationError({"date_fin": "La fin doit suivre le début du semestre."})


class StatutEmploiDuTemps(models.TextChoices):
    BROUILLON = "BROUILLON", "Brouillon"
    VALIDEE = "VALIDEE", "Validé (N1)"
    PUBLIEE = "PUBLIEE", "Publié"


class EmploiDuTemps(TimeStampedModel):
    """État de publication de l'emploi du temps d'un semestre (W1 / E-06)."""

    semestre = models.OneToOneField(
        Semestre,
        on_delete=models.CASCADE,
        related_name="emploi_du_temps",
        verbose_name="semestre",
    )
    statut = models.CharField(
        "statut", max_length=20, choices=StatutEmploiDuTemps.choices,
        default=StatutEmploiDuTemps.BROUILLON,
    )
    verrouille = models.BooleanField(
        "verrouillé", default=False,
        help_text="Vrai après publication : toute modification passe par une demande.",
    )
    valide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="emplois_valides", verbose_name="validé par",
    )
    valide_le = models.DateTimeField("validé le", null=True, blank=True)
    publie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="emplois_publies", verbose_name="publié par",
    )
    publie_le = models.DateTimeField("publié le", null=True, blank=True)

    class Meta:
        verbose_name = "emploi du temps"
        verbose_name_plural = "emplois du temps"

    def __str__(self):
        return f"Emploi du temps {self.semestre} — {self.get_statut_display()}"


class Creneau(TimeStampedModel):
    """Créneau horaire fixe (08:30 – 10:00, 10:15 – 11:45...)."""

    ordre = models.PositiveSmallIntegerField("ordre", unique=True)
    heure_debut = models.TimeField("heure de début")
    heure_fin = models.TimeField("heure de fin")

    class Meta:
        ordering = ("ordre",)
        verbose_name = "créneau"
        verbose_name_plural = "créneaux"

    def __str__(self):
        return f"{self.heure_debut:%H:%M} – {self.heure_fin:%H:%M}"

    def clean(self):
        if self.heure_debut and self.heure_fin and self.heure_debut >= self.heure_fin:
            raise ValidationError({"heure_fin": "La fin doit suivre le début du créneau."})


class StatutSalle(models.TextChoices):
    DISPONIBLE = "DISPONIBLE", "Disponible"
    MAINTENANCE = "MAINTENANCE", "En maintenance"


class Salle(TimeStampedModel):
    """Salle de cours ; son statut est servi par le mock du module R13 (E-03)."""

    code = models.CharField("code", max_length=20, unique=True)
    batiment = models.CharField("bâtiment", max_length=100, blank=True)
    capacite = models.PositiveSmallIntegerField("capacité", default=30)
    equipement = models.CharField("équipement", max_length=200, blank=True)
    statut = models.CharField(
        "statut", max_length=20, choices=StatutSalle.choices,
        default=StatutSalle.DISPONIBLE,
    )

    class Meta:
        ordering = ("code",)
        verbose_name = "salle"
        verbose_name_plural = "salles"

    def __str__(self):
        return self.code


class TypeSeance(models.TextChoices):
    CM = "CM", "Cours magistral"
    TD = "TD", "Travaux dirigés"
    TP = "TP", "Travaux pratiques"


class Jour(models.IntegerChoices):
    LUNDI = 0, "Lundi"
    MARDI = 1, "Mardi"
    MERCREDI = 2, "Mercredi"
    JEUDI = 3, "Jeudi"
    VENDREDI = 4, "Vendredi"
    SAMEDI = 5, "Samedi"


class StatutSeance(models.TextChoices):
    BROUILLON = "BROUILLON", "Brouillon"
    PUBLIEE = "PUBLIEE", "Publiée"
    RATTRAPAGE = "RATTRAPAGE", "Rattrapage"


class Seance(TimeStampedModel):
    """Séance hebdomadaire récurrente, ou séance ponctuelle si ``date_ponctuelle``."""

    semestre = models.ForeignKey(
        Semestre, on_delete=models.PROTECT, related_name="seances",
        verbose_name="semestre",
    )
    module = models.ForeignKey(
        Module, on_delete=models.PROTECT, related_name="seances", verbose_name="module",
    )
    type = models.CharField("type", max_length=5, choices=TypeSeance.choices)
    groupe = models.ForeignKey(
        ModuleGroup, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="seances", verbose_name="groupe",
        help_text="Vide pour un cours magistral donné à toute la promotion.",
    )
    enseignant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="seances_enseignees", verbose_name="enseignant",
    )
    salle = models.ForeignKey(
        Salle, on_delete=models.PROTECT, related_name="seances", verbose_name="salle",
    )
    jour = models.PositiveSmallIntegerField("jour", choices=Jour.choices)
    creneau = models.ForeignKey(
        Creneau, on_delete=models.PROTECT, related_name="seances", verbose_name="créneau",
    )
    date_ponctuelle = models.DateField(
        "date ponctuelle", null=True, blank=True,
        help_text="Vide : séance récurrente chaque semaine. Sinon, séance unique (rattrapage).",
    )
    statut = models.CharField(
        "statut", max_length=20, choices=StatutSeance.choices,
        default=StatutSeance.BROUILLON,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="seances_creees", verbose_name="créée par",
    )

    class Meta:
        ordering = ("jour", "creneau__ordre", "module__code")
        indexes = [
            models.Index(fields=("semestre", "jour", "creneau")),
            models.Index(fields=("enseignant",)),
            models.Index(fields=("salle",)),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(jour__gte=0) & models.Q(jour__lte=5),
                name="seance_jour_valide",
            )
        ]
        verbose_name = "séance"
        verbose_name_plural = "séances"

    def __str__(self):
        return f"{self.module.code} {self.get_type_display()} — {self.get_jour_display()} {self.creneau}"

    def save(self, *args, **kwargs):
        # Une séance ponctuelle est toujours calée sur le jour de sa date.
        if self.date_ponctuelle:
            self.jour = self.date_ponctuelle.weekday()
        super().save(*args, **kwargs)

    def clean(self):
        if (
            self.date_ponctuelle
            and self.semestre_id
            and not (self.semestre.date_debut <= self.date_ponctuelle <= self.semestre.date_fin)
        ):
            raise ValidationError(
                {"date_ponctuelle": "La date doit tomber dans le semestre choisi."}
            )


class TypeDemande(models.TextChoices):
    ABSENCE = "ABSENCE", "Absence de l'enseignant"
    REMPLACEMENT = "REMPLACEMENT", "Remplacement"
    RATTRAPAGE = "RATTRAPAGE", "Séance de rattrapage"


class StatutDemande(models.TextChoices):
    EN_ATTENTE = "EN_ATTENTE", "En attente"
    ACCEPTEE = "ACCEPTEE", "Acceptée"
    REFUSEE = "REFUSEE", "Refusée"


class DemandeModification(TimeStampedModel):
    """Demande de modification après publication : absence, remplacement, rattrapage (E-06 / E-08)."""

    seance = models.ForeignKey(
        Seance, on_delete=models.CASCADE, related_name="demandes",
        verbose_name="séance concernée",
    )
    demandeur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="demandes_modification", verbose_name="demandeur",
    )
    type = models.CharField("type", max_length=20, choices=TypeDemande.choices)
    motif = models.TextField("motif")
    date_proposee = models.DateField("date proposée", null=True, blank=True)
    creneau_propose = models.ForeignKey(
        Creneau, on_delete=models.PROTECT, null=True, blank=True,
        related_name="demandes", verbose_name="créneau proposé",
    )
    salle_proposee = models.ForeignKey(
        Salle, on_delete=models.PROTECT, null=True, blank=True,
        related_name="demandes", verbose_name="salle proposée",
    )
    statut = models.CharField(
        "statut", max_length=20, choices=StatutDemande.choices,
        default=StatutDemande.EN_ATTENTE,
    )
    decide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="demandes_decidees", verbose_name="décidée par",
    )
    decide_le = models.DateTimeField("décidée le", null=True, blank=True)
    commentaire_decision = models.TextField("commentaire de décision", blank=True)
    seance_creee = models.ForeignKey(
        Seance, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="demande_origine", verbose_name="séance créée",
    )

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "demande de modification"
        verbose_name_plural = "demandes de modification"

    def __str__(self):
        return f"{self.get_type_display()} — {self.seance}"


class NotificationType(models.TextChoices):
    INFO = "INFO", "Information"
    EMPLOI_DU_TEMPS = "EMPLOI_DU_TEMPS", "Emploi du temps"
    DEMANDE = "DEMANDE", "Demande"


class Notification(TimeStampedModel):
    """Notification in-app (obligatoire) : publication, décision, changement de séance."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="edt_notifications", verbose_name="destinataire",
    )
    titre = models.CharField("titre", max_length=200)
    message = models.TextField("message")
    type = models.CharField(
        "type", max_length=20, choices=NotificationType.choices,
        default=NotificationType.INFO,
    )
    seance = models.ForeignKey(
        Seance, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="notifications", verbose_name="séance",
    )
    lu = models.BooleanField("lue", default=False)
    lu_le = models.DateTimeField("lue le", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("utilisateur", "lu"))]
        verbose_name = "notification"
        verbose_name_plural = "notifications"

    def __str__(self):
        return f"{self.utilisateur} — {self.titre}"


class JournalAction(TimeStampedModel):
    """Journal horodaté des actions de validation (exigence de sécurité)."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="journal_actions", verbose_name="utilisateur",
    )
    action = models.CharField("action", max_length=50)
    cible_type = models.CharField("type de cible", max_length=50, blank=True)
    cible_id = models.PositiveIntegerField("identifiant de cible", null=True, blank=True)
    details = models.JSONField("détails", default=dict, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "action journalisée"
        verbose_name_plural = "actions journalisées"

    def __str__(self):
        return f"{self.action} — {self.cible_type}#{self.cible_id}"
