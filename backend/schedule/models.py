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

from .constants import (
    AbsenceKind,
    AbsenceStatus,
    CalendarKind,
    PublicationStatus,
    RoomKind,
    SessionStatus,
    SessionType,
    TeacherGrade,
)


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
    department = models.ForeignKey(
        "academic_structure.Department",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rooms",
        verbose_name="departement affectataire",
        help_text="Affectation decidee par N2 ; vide = salle utilisable par toute la faculte.",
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

    def allows_department(self, department_id) -> bool:
        """RG-05 : une salle affectee a un departement ne sert qu'a lui.

        Une salle sans departement affectataire est commune a la faculte.
        """
        return self.department_id is None or self.department_id == department_id


class RoomBooking(TimeStampedModel):
    """Reservation directe d'une salle par un enseignant (sans validation N1).

    Le CDC M1 prevoit que l'enseignant resserve une salle pour un cours ou une
    seance ponctuelle. La reservation est confirmee immediatement apres
    validation des conflits ; le departement (N1) recoit une notification
    d'information, sans circuit REQUESTED/APPROVED.
    """

    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmee"
        CANCELLED = "CANCELLED", "Annulee"

    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, related_name="bookings", verbose_name="salle"
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="room_bookings",
        verbose_name="enseignant",
    )
    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="room_bookings",
        verbose_name="module",
        help_text="Cours concerne, si la reservation est liee a un module.",
    )
    course_label = models.CharField(
        "cours / seance",
        max_length=150,
        blank=True,
        default="",
        help_text="Intitule libre du cours ou de la seance reservee.",
    )
    date = models.DateField("date")
    start_time = models.TimeField("debut")
    end_time = models.TimeField("fin")
    status = models.CharField(
        "statut", max_length=12, choices=Status.choices, default=Status.CONFIRMED
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="creee par",
    )

    class Meta:
        verbose_name = "reservation de salle"
        verbose_name_plural = "reservations de salles"
        ordering = ("date", "start_time", "pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")), name="room_booking_end_after_start"
            ),
        ]
        indexes = [
            models.Index(fields=["date", "room"], name="booking_date_room_idx"),
            models.Index(fields=["teacher", "date"], name="booking_teacher_date_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.room.code} {self.date} {self.start_time:%H:%M}-{self.end_time:%H:%M}"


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

    # Cours supplementaire : seance libre demandee par l'enseignant au
    # departement (aucune seance d'origine, contrairement au rattrapage).
    is_extra = models.BooleanField("cours supplementaire", default=False, db_index=True)
    extra_reason = models.CharField(
        "motif du cours supplementaire", max_length=255, blank=True, default=""
    )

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


class AcademicCalendarEntry(TimeStampedModel):
    """CDC M1 : calendrier academique (jours feries, vacances, Ramadan).

    Une periode bloquante (jour ferie / vacances) interdit la creation de
    seances et est sautee lors de la generation d'une serie hebdomadaire.
    Le Ramadan est enregistre mais n'interdit pas les seances (horaires amenages).
    """

    academic_year = models.ForeignKey(
        "academic_structure.AcademicYear",
        on_delete=models.CASCADE,
        related_name="calendar_entries",
        verbose_name="annee academique",
    )
    kind = models.CharField(
        "type", max_length=10, choices=CalendarKind.choices, default=CalendarKind.HOLIDAY
    )
    label = models.CharField("libelle", max_length=120)
    start_date = models.DateField("du")
    end_date = models.DateField("au")
    blocks_sessions = models.BooleanField(
        "interdit les seances",
        default=True,
        help_text="Faux pour le Ramadan : la periode est signalee mais reste enseignee.",
    )
    notes = models.CharField("remarques", max_length=255, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="cree par",
    )

    class Meta:
        verbose_name = "periode du calendrier academique"
        verbose_name_plural = "periodes du calendrier academique"
        ordering = ("start_date", "pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="calendar_entry_period_valid",
            ),
            models.UniqueConstraint(
                fields=["academic_year", "kind", "label", "start_date"],
                name="uniq_calendar_entry_per_year",
            ),
        ]
        indexes = [
            models.Index(fields=["academic_year", "start_date"], name="calendar_year_start_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.label} ({self.start_date:%d/%m/%Y} - {self.end_date:%d/%m/%Y})"

    def covers(self, day) -> bool:
        return self.start_date <= day <= self.end_date


class TeacherAbsence(TimeStampedModel):
    """CDC M3 : absence d'un enseignant sur une seance planifiee.

    Deux origines : declaree par l'enseignant avant la seance, ou presumee
    automatiquement lorsque la feuille de presence n'est pas ouverte 15 minutes
    apres le debut (RG-14). N1 confirme (la seance est alors annulee et visible
    des etudiants) ou leve l'absence ; l'enseignant peut regulariser un oubli.
    """

    session = models.ForeignKey(
        ScheduleSession,
        on_delete=models.CASCADE,
        related_name="teacher_absences",
        verbose_name="seance",
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="teacher_absences",
        verbose_name="enseignant",
    )
    kind = models.CharField("origine", max_length=12, choices=AbsenceKind.choices)
    status = models.CharField(
        "statut", max_length=12, choices=AbsenceStatus.choices, default=AbsenceStatus.DECLARED
    )
    reason = models.CharField("motif", max_length=255, blank=True, default="")
    detected_at = models.DateTimeField("detectee le", null=True, blank=True)
    regularized_at = models.DateTimeField("regularisee le", null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="decidee par",
    )
    decided_at = models.DateTimeField("decidee le", null=True, blank=True)
    decision_reason = models.CharField("motif de la decision", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "absence enseignant"
        verbose_name_plural = "absences enseignants"
        ordering = ("-created_at", "-pk")
        constraints = [
            models.UniqueConstraint(
                fields=["session"],
                condition=Q(status__in=("DECLARED", "PRESUMED", "REGULARIZED")),
                name="uniq_open_teacher_absence_per_session",
            ),
        ]
        indexes = [
            models.Index(fields=["teacher", "status"], name="teacher_absence_teacher_idx"),
            models.Index(fields=["status", "created_at"], name="teacher_absence_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.teacher} - {self.session} ({self.get_status_display()})"


class TeacherWorkloadProfile(TimeStampedModel):
    """CDC M0 / RG-15 / RG-18 : grade et charge hebdomadaire de reference.

    Le grade determine la charge de reference ; N1 (ou N2/N3) peut l'ajuster.
    Les vacataires ne deposent pas de voeux : N1 les affecte directement (RG-22).
    """

    teacher = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workload_profile",
        verbose_name="enseignant",
    )
    grade = models.CharField(
        "grade", max_length=12, choices=TeacherGrade.choices, default=TeacherGrade.ASSISTANT
    )
    weekly_reference = models.DecimalField(
        "charge hebdomadaire de reference (h)", max_digits=5, decimal_places=2, default=10
    )
    is_vacataire = models.BooleanField("vacataire", default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="modifie par",
    )

    class Meta:
        verbose_name = "profil de charge enseignant"
        verbose_name_plural = "profils de charge enseignants"
        constraints = [
            models.CheckConstraint(
                condition=Q(weekly_reference__gte=0), name="workload_reference_non_negative"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.teacher} ({self.get_grade_display()})"


class DepartmentSettings(TimeStampedModel):
    """CDC M0 / RG-02 / RG-15 / RG-18 : parametrage du departement par N1.

    Scope ``(department, academic_year)``. Un departement sans ligne ici suit
    les valeurs par defaut du CDC (``schedule.constants``) : la creation de ce
    parametrage n'est jamais obligatoire pour que l'EDT fonctionne.

    La pause dejeuner est portee ici (``break_start``/``break_duration_minutes``) ;
    les creneaux eux-memes sont des lignes ``DepartmentTimeSlot`` liees, pour
    que la grille normale et la grille Ramadan (RG-02) aient chacune un nombre
    de creneaux libre.
    """

    department = models.ForeignKey(
        "academic_structure.Department",
        on_delete=models.CASCADE,
        related_name="schedule_settings",
        verbose_name="departement",
    )
    academic_year = models.ForeignKey(
        "academic_structure.AcademicYear",
        on_delete=models.CASCADE,
        related_name="department_schedule_settings",
        verbose_name="annee academique",
    )
    break_start = models.TimeField("debut de la pause", default="12:50")
    break_duration_minutes = models.PositiveSmallIntegerField("duree de la pause (min)", default=10)
    #: RG-15 : ponderations TD/TP (CM reste a 1.0, cf. formule CDC) ; aucune
    #: valeur n'est imposee par le CDC, 1.0/0.5 restent le defaut applicatif.
    workload_td_weight = models.DecimalField("ponderation TD", max_digits=4, decimal_places=2, default=1)
    workload_tp_weight = models.DecimalField("ponderation TP", max_digits=4, decimal_places=2, default=0.5)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="modifie par",
    )

    class Meta:
        verbose_name = "parametrage du departement (EDT)"
        verbose_name_plural = "parametrages du departement (EDT)"
        constraints = [
            models.UniqueConstraint(
                fields=["department", "academic_year"], name="uniq_department_settings_per_year"
            ),
            models.CheckConstraint(
                condition=Q(workload_td_weight__gte=0) & Q(workload_tp_weight__gte=0),
                name="department_settings_weights_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(break_duration_minutes__gte=0), name="department_settings_break_non_negative"
            ),
        ]

    def __str__(self) -> str:
        return f"Parametrage {self.department.code} ({self.academic_year.label})"


class DepartmentTimeSlot(TimeStampedModel):
    """CDC RG-02 : un creneau (debut, fin) de la grille normale ou Ramadan d'un departement."""

    class Grid(models.TextChoices):
        NORMAL = "NORMAL", "Grille normale"
        RAMADAN = "RAMADAN", "Grille Ramadan"

    settings = models.ForeignKey(
        DepartmentSettings, on_delete=models.CASCADE, related_name="time_slots", verbose_name="parametrage"
    )
    grid = models.CharField("grille", max_length=10, choices=Grid.choices, default=Grid.NORMAL)
    index = models.PositiveSmallIntegerField("rang")
    start_time = models.TimeField("debut")
    end_time = models.TimeField("fin")

    class Meta:
        verbose_name = "creneau de departement"
        verbose_name_plural = "creneaux de departement"
        ordering = ["settings_id", "grid", "index"]
        constraints = [
            models.UniqueConstraint(fields=["settings", "grid", "index"], name="uniq_department_slot_index"),
            models.CheckConstraint(condition=Q(start_time__lt=F("end_time")), name="department_slot_time_order"),
        ]

    def __str__(self) -> str:
        return f"{self.get_grid_display()} #{self.index} {self.start_time}-{self.end_time}"


class GradeReferenceLoad(TimeStampedModel):
    """CDC RG-18 : charge hebdomadaire de reference par grade, saisie par N1."""

    settings = models.ForeignKey(
        DepartmentSettings, on_delete=models.CASCADE, related_name="grade_references", verbose_name="parametrage"
    )
    grade = models.CharField("grade", max_length=12, choices=TeacherGrade.choices)
    weekly_reference = models.DecimalField("charge hebdomadaire de reference (h)", max_digits=5, decimal_places=2)

    class Meta:
        verbose_name = "charge de reference par grade"
        verbose_name_plural = "charges de reference par grade"
        constraints = [
            models.UniqueConstraint(fields=["settings", "grade"], name="uniq_grade_reference_per_settings"),
            models.CheckConstraint(condition=Q(weekly_reference__gte=0), name="grade_reference_non_negative"),
        ]

    def __str__(self) -> str:
        return f"{self.grade} : {self.weekly_reference} h"


class DebtSessionChoice(TimeStampedModel):
    """CDC RG-21 / E-10 : choix de l'etudiant endette en cas de chevauchement.

    Le chevauchement est entre la seance (datee) du module en dette et une
    seance de la cohorte d'origine de l'etudiant, au meme jour et au meme
    creneau (``schedule.department_settings`` n'intervient pas ici : deux
    seances au meme horaire reel se chevauchent, quelle que soit la grille).
    Une inscription en dette peut avoir **plusieurs** chevauchements
    hebdomadaires distincts (ex. grille normale et grille Ramadan, qui ne
    partagent ni jour ni horaires reels) : chacun est un choix independant,
    identifie par ``(conflict_weekday, conflict_start_time,
    conflict_end_time)`` — le creneau du cote « dette » du conflit, qui est
    stable d'une semaine sur l'autre et sert de cle naturelle (cf.
    ``services.conflicts``, qui dedupliquee ses paires sur la meme cle). Une
    seule ligne par (inscription, creneau de conflit) : un nouveau choix sur
    ce creneau remplace l'ancien (l'audit garde trace des changements).
    """

    debt_enrollment = models.ForeignKey(
        "academic_structure.DebtEnrollment",
        on_delete=models.CASCADE,
        related_name="session_choices",
        verbose_name="inscription en dette",
    )
    #: Identifie le chevauchement hebdomadaire concerne par ce choix (cote
    #: « dette » du conflit) : independant de la date exacte et de la grille,
    #: pour que le choix s'applique a toute seance datee du meme creneau reel
    #: (cf. services.same_slot).
    conflict_weekday = models.PositiveSmallIntegerField("jour de semaine du conflit")
    conflict_start_time = models.TimeField("heure de debut du conflit")
    conflict_end_time = models.TimeField("heure de fin du conflit")
    #: Seance **suivie** par l'etudiant pour ce chevauchement : celle du
    #: module en dette, ou celle de sa cohorte d'origine (il saute alors la
    #: dette ce crenau-la). Le choix s'applique a toute seance qui partage
    #: le meme jour de semaine et le meme horaire (cf. services.same_slot).
    chosen_session = models.ForeignKey(
        "schedule.ScheduleSession",
        on_delete=models.CASCADE,
        related_name="debt_choices",
        verbose_name="seance suivie",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="choisi par",
    )

    class Meta:
        verbose_name = "choix de seance (etudiant endette)"
        verbose_name_plural = "choix de seance (etudiants endettes)"
        constraints = [
            models.UniqueConstraint(
                fields=["debt_enrollment", "conflict_weekday", "conflict_start_time", "conflict_end_time"],
                name="unique_debt_choice_per_conflict_slot",
            )
        ]

    def __str__(self) -> str:
        return f"{self.debt_enrollment} -> seance {self.chosen_session_id}"


class ExamSession(TimeStampedModel):
    """CDC M1 : seance d'examen (EMD) planifiee avec les memes regles de conflit.

    Une EMD est planifiee au niveau d'une section (parcours + niveau) : elle
    occupe toute la section et bloque donc tous ses groupes (RG-06), comme un
    CM. Les surveillants (bonus E-12) ne sont pas geres par ce modele.
    """

    academic_year = models.ForeignKey(
        "academic_structure.AcademicYear",
        on_delete=models.PROTECT,
        related_name="exam_sessions",
        verbose_name="annee academique",
    )
    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.PROTECT,
        related_name="exam_sessions",
        verbose_name="module",
    )
    program = models.ForeignKey(
        "academic_structure.Program",
        on_delete=models.PROTECT,
        related_name="exam_sessions",
        verbose_name="parcours",
    )
    level = models.PositiveSmallIntegerField("niveau", default=1)
    date = models.DateField("date")
    start_time = models.TimeField("debut")
    end_time = models.TimeField("fin")
    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, related_name="exam_sessions", verbose_name="salle"
    )
    status = models.CharField(
        "statut", max_length=10, choices=SessionStatus.choices, default=SessionStatus.DRAFT
    )
    notes = models.CharField("remarques", max_length=255, blank=True, default="")
    published_at = models.DateTimeField("publiee le", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="creee par",
    )

    class Meta:
        verbose_name = "seance d'examen (EMD)"
        verbose_name_plural = "seances d'examen (EMD)"
        ordering = ["date", "start_time", "program__code"]
        indexes = [
            models.Index(fields=["date", "room"]),
            models.Index(fields=["date", "program", "level"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(start_time__lt=F("end_time")),
                name="exam_session_time_order",
            ),
        ]

    def __str__(self) -> str:
        return f"EMD {self.module} - {self.program} ({self.date})"
