"""Modeles M0 : campagne de voeux, besoins d'enseignement, voeux, propositions.

Regles serveur portees par les contraintes :
* un seul besoin par (campagne, module, type de seance) ;
* un seul voeu par (campagne, enseignant) ;
* rangs uniques par fiche (1..N) et module non repete pour un meme type ;
* une seule proposition par besoin couvert (campagne, module, type).
"""
from __future__ import annotations

from django.conf import settings
from django.db import models

from academic_structure.models import AcademicYear, Department, Module, TeachingAssignment
from core.models import TimeStampedModel


class CampaignStatus(models.TextChoices):
    DRAFT = "DRAFT", "Brouillon"
    OPEN = "OPEN", "Ouverte"
    CLOSED = "CLOSED", "Fermee"


class WishStatus(models.TextChoices):
    DRAFT = "DRAFT", "En cours"
    SUBMITTED = "SUBMITTED", "Deposee"


class ProposalSource(models.TextChoices):
    WISH = "WISH", "Issue des voeux"
    DIRECT = "DIRECT", "Affectation directe (vacataire)"


class ProposalStatus(models.TextChoices):
    PROPOSED = "PROPOSED", "Proposee"
    CONFIRMED = "CONFIRMED", "Confirmee"
    REJECTED = "REJECTED", "Retiree"


class WishCampaign(TimeStampedModel):
    """CDC M0 / RG-17 : campagne de voeux ouverte et fermee par N1."""

    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.CASCADE, related_name="wish_campaigns", verbose_name="annee academique"
    )
    department = models.ForeignKey(
        Department, on_delete=models.CASCADE, related_name="wish_campaigns", verbose_name="departement"
    )
    title = models.CharField("intitule", max_length=120)
    opens_at = models.DateTimeField("ouverture")
    closes_at = models.DateTimeField("fermeture")
    status = models.CharField("statut", max_length=10, choices=CampaignStatus.choices, default=CampaignStatus.DRAFT)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="wish_campaigns_created", verbose_name="creee par",
    )
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="wish_campaigns_closed", verbose_name="fermee par",
    )
    closed_at = models.DateTimeField("fermee le", null=True, blank=True)
    reminder_sent_at = models.DateTimeField("rappel envoye le", null=True, blank=True)

    class Meta:
        verbose_name = "campagne de voeux"
        verbose_name_plural = "campagnes de voeux"
        ordering = ["-opens_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["department", "academic_year"], name="uniq_wish_campaign_per_department_year"
            ),
            models.CheckConstraint(condition=models.Q(closes_at__gt=models.F("opens_at")), name="wish_campaign_window"),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.department.code} {self.academic_year.label})"


class TeachingNeed(TimeStampedModel):
    """Besoin d'enseignement a couvrir : module, type de seance, seances/semaine."""

    campaign = models.ForeignKey(
        WishCampaign, on_delete=models.CASCADE, related_name="needs", verbose_name="campagne"
    )
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="teaching_needs", verbose_name="module")
    session_type = models.CharField("type de seance", max_length=2, default="CM")
    weekly_sessions = models.PositiveSmallIntegerField("seances par semaine", default=1)

    class Meta:
        verbose_name = "besoin d'enseignement"
        verbose_name_plural = "besoins d'enseignement"
        ordering = ["module__code", "session_type"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "module", "session_type"], name="uniq_need_per_campaign_module_type"
            ),
            models.CheckConstraint(condition=models.Q(weekly_sessions__gte=1), name="need_weekly_sessions_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.module.full_code} {self.session_type} x{self.weekly_sessions}"


class TeacherWish(TimeStampedModel):
    """CDC M0 : fiche de voeux d'un enseignant (une par campagne)."""

    campaign = models.ForeignKey(
        WishCampaign, on_delete=models.CASCADE, related_name="wishes", verbose_name="campagne"
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teaching_wishes", verbose_name="enseignant"
    )
    status = models.CharField("statut", max_length=10, choices=WishStatus.choices, default=WishStatus.DRAFT)
    submitted_at = models.DateTimeField("deposee le", null=True, blank=True)
    #: Creneaux preferes / indisponibles declares (libelles officiels ou dates + creneau).
    preferred_slots = models.JSONField("creneaux preferes", default=list, blank=True)
    unavailable_slots = models.JSONField("creneaux indisponibles", default=list, blank=True)

    class Meta:
        verbose_name = "fiche de voeux"
        verbose_name_plural = "fiches de voeux"
        ordering = ["-submitted_at", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["campaign", "teacher"], name="uniq_wish_sheet_per_campaign_teacher")
        ]

    def __str__(self) -> str:
        return f"{self.teacher.matricule} - {self.campaign.title}"


class WishChoice(TimeStampedModel):
    """CDC M0 / RG-17 : choix classes (au moins 3 au depot)."""

    wish = models.ForeignKey(TeacherWish, on_delete=models.CASCADE, related_name="choices", verbose_name="fiche")
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="wish_choices", verbose_name="module")
    rank = models.PositiveSmallIntegerField("rang")
    session_type = models.CharField("type de seance", max_length=2, default="CM")
    weekly_sessions = models.PositiveSmallIntegerField("seances par semaine", default=1)

    class Meta:
        verbose_name = "choix de voeu"
        verbose_name_plural = "choix de voeux"
        ordering = ["wish", "rank"]
        constraints = [
            models.UniqueConstraint(fields=["wish", "rank"], name="uniq_wish_choice_rank"),
            models.UniqueConstraint(fields=["wish", "module", "session_type"], name="uniq_wish_choice_module_type"),
            models.CheckConstraint(
                condition=models.Q(rank__gte=1) & models.Q(rank__lte=10), name="wish_choice_rank_range"
            ),
            models.CheckConstraint(condition=models.Q(weekly_sessions__gte=1), name="wish_choice_weekly_positive"),
        ]

    def __str__(self) -> str:
        return f"#{self.rank} {self.module.code} {self.session_type}"


class ChargeProposal(TimeStampedModel):
    """CDC M0 : affectation proposee puis confirmee (ou affectation directe)."""

    campaign = models.ForeignKey(
        WishCampaign, on_delete=models.CASCADE, related_name="proposals", verbose_name="campagne"
    )
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="charge_proposals", verbose_name="module")
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="charge_proposals", verbose_name="enseignant"
    )
    session_type = models.CharField("type de seance", max_length=2, default="CM")
    weekly_sessions = models.PositiveSmallIntegerField("seances par semaine", default=1)
    source = models.CharField("origine", max_length=8, choices=ProposalSource.choices, default=ProposalSource.WISH)
    status = models.CharField(
        "statut", max_length=10, choices=ProposalStatus.choices, default=ProposalStatus.PROPOSED
    )
    rank_used = models.PositiveSmallIntegerField("rang du voeu utilise", null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="charge_proposals_decided", verbose_name="decidee par",
    )
    decided_at = models.DateTimeField("decidee le", null=True, blank=True)
    teaching_assignment = models.OneToOneField(
        TeachingAssignment, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="charge_proposal", verbose_name="affectation P1",
    )

    class Meta:
        verbose_name = "proposition d'affectation"
        verbose_name_plural = "propositions d'affectation"
        ordering = ["module__code", "session_type", "teacher__last_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "module", "session_type"], name="uniq_charge_proposal_per_need"
            ),
            models.CheckConstraint(condition=models.Q(weekly_sessions__gte=1), name="proposal_weekly_positive"),
        ]

    def __str__(self) -> str:
        return f"{self.module.code} {self.session_type} -> {self.teacher.matricule}"
