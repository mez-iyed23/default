"""Modeles du module M1 - emploi du temps.

Integration au socle P1 (aucun doublon d'entite) :

  * enseignant / etudiant = ``authentication.User`` ;
  * module, parcours, semestre, annee = ``academic_structure`` ; le parcours,
    le semestre, l'annee et le niveau d'une seance sont **deduits du module**
    (module -> UE -> semestre -> annee), jamais saisis librement ;
  * groupe = (parcours, niveau, annee academique), comme dans P3, avec un
    libelle de sous-groupe optionnel (``G1``, ``TP2``...) ; vide = promotion
    entiere ;
  * notifications = ``notifications`` (P1) ; validation de publication =
    ``workflows`` (P1, type ``schedule_publication``).

La salle n'existe pas dans le socle : elle est donc portee par ce module.

Integration P3 (presences) : chaque seance expose les cles attendues par la
feuille de presence (``module_id``, ``program_id``, ``level``,
``academic_year_id``, ``slot``, ``session_date``) et son identifiant sert de
``timetable_session_id``. P3 ne depend pas de ce module.
"""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from core.models import TimeStampedModel

from .constants import PublicationStatus, RoomKind, SessionStatus, SessionType


class Room(TimeStampedModel):
    """Salle d'enseignement."""

    code = models.CharField("code", max_length=20, unique=True)
    name = models.CharField("nom", max_length=100)
    building = models.CharField("batiment", max_length=100, blank=True, default="")
    capacity = models.PositiveSmallIntegerField("capacite", default=30)
    kind = models.CharField("type", max_length=10, choices=RoomKind.choices, default=RoomKind.SALLE)
    faculty = models.ForeignKey(
        "academic_structure.Faculty",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rooms",
        verbose_name="faculte",
        help_text="Faculte gestionnaire ; vide = salle commune (N3).",
    )
    is_active = models.BooleanField("active", default=True)
    # Maintenance (R13) : la salle ne peut pas etre reservee du ``maintenance_start``
    # au ``maintenance_end`` inclus (fin vide = jusqu'a nouvel ordre).
    maintenance_start = models.DateField("maintenance du", null=True, blank=True)
    maintenance_end = models.DateField("maintenance au", null=True, blank=True)
    maintenance_reason = models.CharField("motif de maintenance", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "salle"
        verbose_name_plural = "salles"
        ordering = ("code",)
        constraints = [
            models.CheckConstraint(condition=Q(capacity__gte=1), name="room_capacity_positive"),
            models.CheckConstraint(
                condition=Q(maintenance_end__isnull=True)
                | Q(maintenance_start__isnull=False, maintenance_end__gte=F("maintenance_start")),
                name="room_maintenance_period_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"

    def under_maintenance(self, day) -> bool:
        """Vrai si la salle est en maintenance le jour ``day``."""
        if self.maintenance_start is None or day < self.maintenance_start:
            return False
        return self.maintenance_end is None or day <= self.maintenance_end


class ScheduleSession(TimeStampedModel):
    """Seance planifiee de l'emploi du temps (cours, TD, TP, rattrapage)."""

    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.PROTECT,
        related_name="schedule_sessions",
        verbose_name="module",
    )
    program = models.ForeignKey(
        "academic_structure.Program",
        on_delete=models.PROTECT,
        related_name="schedule_sessions",
        verbose_name="parcours",
    )
    semester = models.ForeignKey(
        "academic_structure.Semester",
        on_delete=models.PROTECT,
        related_name="schedule_sessions",
        verbose_name="semestre",
    )
    academic_year = models.ForeignKey(
        "academic_structure.AcademicYear",
        on_delete=models.PROTECT,
        related_name="schedule_sessions",
        verbose_name="annee academique",
    )
    level = models.PositiveSmallIntegerField("niveau", default=1)
    group_label = models.CharField(
        "sous-groupe",
        max_length=16,
        blank=True,
        default="",
        help_text="Vide = promotion entiere ; sinon sous-groupe (G1, TP2...).",
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="schedule_sessions",
        verbose_name="enseignant",
    )
    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, related_name="sessions", verbose_name="salle"
    )
    session_type = models.CharField(
        "type de seance", max_length=4, choices=SessionType.choices, default=SessionType.CM
    )
    date = models.DateField("date")
    start_time = models.TimeField("debut")
    end_time = models.TimeField("fin")
    status = models.CharField(
        "statut", max_length=10, choices=SessionStatus.choices, default=SessionStatus.DRAFT
    )
    notes = models.CharField("remarques", max_length=255, blank=True, default="")

    # Serie hebdomadaire (creation groupee d'un meme creneau sur plusieurs semaines).
    series_id = models.UUIDField("serie", null=True, blank=True, db_index=True)

    # Rattrapage (bonus) : seance qui remplace une seance annulee.
    is_makeup = models.BooleanField("rattrapage", default=False)
    original_session = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="makeups",
        verbose_name="seance rattrapee",
    )
    makeup_reason = models.CharField("motif du rattrapage", max_length=255, blank=True, default="")
    decision_reason = models.CharField("motif de decision", max_length=255, blank=True, default="")
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="decide par",
    )

    published_at = models.DateTimeField("publiee le", null=True, blank=True)
    cancelled_at = models.DateTimeField("annulee le", null=True, blank=True)
    cancellation_reason = models.CharField("motif d'annulation", max_length=255, blank=True, default="")
    revision = models.PositiveIntegerField("revision", default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="cree par",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="modifie par",
    )

    class Meta:
        verbose_name = "seance"
        verbose_name_plural = "seances"
        ordering = ("date", "start_time", "pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")), name="schedule_session_end_after_start"
            ),
            models.CheckConstraint(
                condition=Q(is_makeup=False) | Q(original_session__isnull=False),
                name="schedule_makeup_has_original",
            ),
            # Un seul rattrapage actif par seance annulee.
            models.UniqueConstraint(
                fields=["original_session"],
                condition=Q(status__in=["DRAFT", "PUBLISHED", "REQUESTED"]),
                name="uniq_active_makeup_per_session",
            ),
        ]
        indexes = [
            models.Index(fields=["date", "teacher"], name="sched_date_teacher_idx"),
            models.Index(fields=["date", "room"], name="sched_date_room_idx"),
            models.Index(
                fields=["date", "program", "level", "academic_year"], name="sched_date_group_idx"
            ),
            models.Index(fields=["semester", "status"], name="sched_semester_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.module_id} {self.date} {self.start_time:%H:%M}-{self.end_time:%H:%M}"

    @property
    def is_locked(self) -> bool:
        return self.status == SessionStatus.PUBLISHED

    @property
    def slot(self) -> str:
        """Creneau transmis a P3 (fait partie de l'identite de la feuille)."""
        value = f"{self.start_time:%H:%M}-{self.end_time:%H:%M}"
        if self.group_label:
            value = f"{value} {self.group_label}"
        return value[:32]


class TimetablePublication(TimeStampedModel):
    """Demande de publication de l'emploi du temps d'un semestre.

    La decision passe par le circuit de validation P1 (``WorkflowRequest`` de
    type ``schedule_publication``, valide par N2/N3). Seules les seances
    listees au moment de la demande sont publiees.
    """

    semester = models.ForeignKey(
        "academic_structure.Semester",
        on_delete=models.PROTECT,
        related_name="timetable_publications",
        verbose_name="semestre",
    )
    program = models.ForeignKey(
        "academic_structure.Program",
        on_delete=models.PROTECT,
        related_name="timetable_publications",
        verbose_name="parcours",
    )
    status = models.CharField(
        "statut", max_length=10, choices=PublicationStatus.choices, default=PublicationStatus.PENDING
    )
    workflow = models.OneToOneField(
        "workflows.WorkflowRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="timetable_publication",
        verbose_name="demande de validation",
    )
    session_ids = models.JSONField("seances concernees", default=list, blank=True)
    published_count = models.PositiveIntegerField("seances publiees", default=0)
    comment = models.CharField("commentaire", max_length=255, blank=True, default="")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="demandee par",
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="decidee par",
    )
    decided_at = models.DateTimeField("decidee le", null=True, blank=True)
    decision_reason = models.CharField("motif", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "publication d'emploi du temps"
        verbose_name_plural = "publications d'emploi du temps"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["semester"],
                condition=Q(status="PENDING"),
                name="uniq_pending_publication_per_semester",
            )
        ]

    def __str__(self) -> str:
        return f"Publication {self.semester_id} ({self.status})"
