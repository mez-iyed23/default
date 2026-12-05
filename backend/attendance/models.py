"""Modeles du module P3 - presences.

Integration au socle P1 :

  * etudiants / enseignants = ``settings.AUTH_USER_MODEL`` (authentication.User) ;
  * module et parcours = ``academic_structure.Module`` / ``Program`` ;
  * groupe = (parcours, niveau, annee academique), identite portee par
    ``StudentEnrollment`` ; il n'existe donc pas de modele « groupe » ici ;
  * la liste des inscrits est figee a l'ouverture de la feuille (``roster``)
    pour que l'historique reste stable meme si les inscriptions changent.

Emploi du temps : le module M1 ``schedule`` (``/api/v1/schedule/``) est le seul
systeme d'emploi du temps ; ``timetable_session_id`` contient l'identifiant d'une
``schedule.ScheduleSession``. Ce lien reste optionnel et sans cle etrangere : P3
n'importe jamais M1 et une feuille peut exister sans seance planifiee. (Les
libelles « P2 » des champs ``slot`` / ``timetable_session_id`` designent ce meme
module ; ils ne sont pas renommes pour ne pas generer de migration P3.)
"""
from __future__ import annotations

import os
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone

from .constants import (
    ABSENCE_STATE_CHOICES,
    ALERT_AUDIENCE_CHOICES,
    ALERT_LEVEL_CHOICES,
    ALERT_REVIEW_STATUS_CHOICES,
    ATTENDANCE_METHOD_CHOICES,
    ATTENDANCE_STATUS_CHOICES,
    EXCLUSION_STATUS_CHOICES,
    JUSTIFICATION_STATUS_CHOICES,
    PROGRES_SYNC_STATUS_CHOICES,
    SESSION_STATUS_CHOICES,
    SESSION_TYPE_CHOICES,
    AbsenceState,
    AlertReviewStatus,
    AttendanceMethod,
    AttendanceStatus,
    ExclusionStatus,
    JustificationStatus,
    ProgresSyncStatus,
    SessionStatus,
)


def private_justification_storage():
    """Stockage prive : aucun URL public ne peut exposer le PDF."""
    from django.core.files.storage import FileSystemStorage

    root = getattr(settings, "ATTENDANCE_PRIVATE_MEDIA_ROOT", None) or os.path.join(
        settings.MEDIA_ROOT, "attendance_private"
    )
    return FileSystemStorage(location=root, base_url=None)


def justification_upload_path(instance: "Justification", filename: str) -> str:
    """Chemin prive et imprevisible : jamais servi comme media public."""
    extension = os.path.splitext(filename or "")[1].lower() or ".pdf"
    return f"attendance/justifications/{instance.record_id or 0}/{uuid4().hex}{extension}"


class AttendanceSession(models.Model):
    """Feuille de presence : un module, un groupe, une date."""

    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.PROTECT,
        related_name="attendance_sessions",
        verbose_name="module",
    )
    program = models.ForeignKey(
        "academic_structure.Program",
        on_delete=models.PROTECT,
        related_name="attendance_sessions",
        verbose_name="parcours",
    )
    academic_year = models.ForeignKey(
        "academic_structure.AcademicYear",
        on_delete=models.PROTECT,
        related_name="attendance_sessions",
        verbose_name="annee academique",
    )
    level = models.PositiveSmallIntegerField("niveau", default=1)
    slot = models.CharField(
        "creneau",
        max_length=32,
        blank=True,
        default="",
        help_text="Creneau de l'emploi du temps (P2) ; vide si non fourni.",
    )
    timetable_session_id = models.PositiveBigIntegerField(
        "seance P2",
        null=True,
        blank=True,
        db_index=True,
        help_text="Identifiant de la seance dans l'emploi du temps (P2), si disponible.",
    )
    session_type = models.CharField(
        "type de seance",
        max_length=4,
        choices=SESSION_TYPE_CHOICES,
        blank=True,
        default="",
        help_text="CM / TD / TP ; deduit de la seance M1 liee. RG-11 : les CM ne "
        "comptent pas par defaut dans le seuil d'absences.",
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendance_sessions_opened",
        verbose_name="enseignant",
    )
    method = models.CharField(
        "methode",
        max_length=10,
        choices=ATTENDANCE_METHOD_CHOICES,
        default=AttendanceMethod.MANUAL,
    )
    status = models.CharField(
        "statut", max_length=10, choices=SESSION_STATUS_CHOICES, default=SessionStatus.OPEN
    )
    session_date = models.DateField("date", default=timezone.localdate)
    # Instantane des inscrits a l'ouverture.
    # Format : [{"id": 12, "matricule": "MAT001", "name": "Nom Prenom"}]
    roster = models.JSONField("liste des inscrits", default=list, blank=True)
    qr_secret = models.CharField("secret QR", max_length=64, blank=True, default="")
    qr_started_at = models.DateTimeField("QR ouvert le", null=True, blank=True)
    qr_closed_at = models.DateTimeField("QR ferme le", null=True, blank=True)
    closed_at = models.DateTimeField("fermee le", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "feuille de presence"
        verbose_name_plural = "feuilles de presence"
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "module",
                    "program",
                    "level",
                    "academic_year",
                    "session_date",
                    "slot",
                ],
                name="uniq_attendance_session_slot",
            )
        ]
        indexes = [
            models.Index(fields=["program", "level"]),
            models.Index(fields=["teacher", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.module_label} - {self.group_label} - {self.session_date}"

    # -- Lecture ------------------------------------------------------------
    @property
    def group_id(self) -> int:
        """Identifiant du groupe = identifiant du parcours (integration P1)."""
        return self.program_id

    @property
    def group_label(self) -> str:
        return f"{self.program.code} L{self.level}"

    @property
    def module_label(self) -> str:
        return self.module.name if self.module_id else ""

    @property
    def is_open(self) -> bool:
        return self.status == SessionStatus.OPEN

    @property
    def qr_active(self) -> bool:
        return bool(self.qr_secret) and self.qr_closed_at is None and self.is_open

    @property
    def roster_ids(self) -> set[int]:
        ids: set[int] = set()
        for entry in self.roster or []:
            try:
                ids.add(int(entry.get("id")))
            except (TypeError, ValueError):
                continue
        return ids

    def roster_entry(self, *, student_id: int | None = None, matricule: str | None = None):
        """Retourne l'entree du roster correspondant, ou None."""
        wanted = (matricule or "").strip().lower()
        for entry in self.roster or []:
            try:
                entry_id = int(entry.get("id"))
            except (TypeError, ValueError):
                continue
            if student_id is not None and entry_id == int(student_id):
                return entry
            if wanted and str(entry.get("matricule", "")).strip().lower() == wanted:
                return entry
        return None


class AttendanceRecord(models.Model):
    """Presence ou absence d'un etudiant pour une feuille de presence."""

    attendance_session = models.ForeignKey(
        AttendanceSession, on_delete=models.CASCADE, related_name="records"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendance_records",
        verbose_name="etudiant",
    )
    matricule = models.CharField("matricule", max_length=32, db_index=True)
    student_name = models.CharField("nom", max_length=150, blank=True, default="")
    status = models.CharField("statut", max_length=10, choices=ATTENDANCE_STATUS_CHOICES)
    method = models.CharField("methode", max_length=10, choices=ATTENDANCE_METHOD_CHOICES)
    absence_state = models.CharField(
        "etat de l'absence",
        max_length=15,
        choices=ABSENCE_STATE_CHOICES,
        default=AbsenceState.NONE,
    )
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_records_marked",
        verbose_name="enregistre par",
    )
    marked_at = models.DateTimeField("enregistre le", default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "presence"
        verbose_name_plural = "presences"
        ordering = ("student_name", "matricule")
        constraints = [
            models.UniqueConstraint(
                fields=["attendance_session", "student"],
                name="uniq_attendance_record_per_session_student",
            )
        ]
        indexes = [
            models.Index(fields=["student", "status"]),
            models.Index(fields=["student", "absence_state"]),
        ]

    def __str__(self) -> str:
        return f"{self.matricule} - {self.status}"

    @property
    def is_absent(self) -> bool:
        return self.status == AttendanceStatus.ABSENT


class Justification(models.Model):
    """Justificatif PDF depose par un etudiant, instruit par le departement (N1)."""

    record = models.OneToOneField(
        AttendanceRecord, on_delete=models.CASCADE, related_name="justification"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="attendance_justifications",
        verbose_name="etudiant",
    )
    reason = models.TextField("motif")
    document = models.FileField(
        "document",
        upload_to=justification_upload_path,
        storage=private_justification_storage,
        max_length=255,
        blank=True,
        default="",
    )
    original_filename = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(
        "statut",
        max_length=10,
        choices=JUSTIFICATION_STATUS_CHOICES,
        default=JustificationStatus.PENDING,
    )
    submitted_at = models.DateTimeField("depose le", default=timezone.now)
    deadline_at = models.DateTimeField("date limite")
    decided_at = models.DateTimeField("decide le", null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_justifications_decided",
        verbose_name="decide par",
    )
    rejection_reason = models.TextField("motif du rejet", blank=True, default="")

    class Meta:
        verbose_name = "justificatif"
        verbose_name_plural = "justificatifs"
        ordering = ("-submitted_at",)

    def __str__(self) -> str:
        return f"Justificatif {self.pk} ({self.status})"


class AbsenceCounter(models.Model):
    """Compteurs recalcules par (etudiant, module) - jamais incrementes a la main."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="absence_counters",
        verbose_name="etudiant",
    )
    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.CASCADE,
        related_name="absence_counters",
        verbose_name="module",
    )
    program = models.ForeignKey(
        "academic_structure.Program",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="absence_counters",
        verbose_name="parcours",
    )
    total_sessions = models.PositiveIntegerField(default=0)
    present_count = models.PositiveIntegerField(default=0)
    absent_count = models.PositiveIntegerField(default=0)
    justified_count = models.PositiveIntegerField(default=0)
    unjustified_count = models.PositiveIntegerField(default=0)
    counted_unjustified_count = models.PositiveIntegerField(
        "absences non justifiees comptees",
        default=0,
        help_text="RG-11/RG-12 : absences non justifiees retenues pour le seuil "
        "(module comptabilise, CM exclus sauf configuration N1).",
    )
    pending_count = models.PositiveIntegerField(default=0)
    attendance_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    absence_rate = models.DecimalField(
        "taux d'absenteisme", max_digits=5, decimal_places=2, default=0
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "compteur d'absences"
        verbose_name_plural = "compteurs d'absences"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "module"], name="uniq_absence_counter_per_student_module"
            )
        ]
        ordering = ("-unjustified_count", "student_id")

    def __str__(self) -> str:
        return f"{self.student_id}/{self.module_id}: {self.unjustified_count} NJ"

    @property
    def module_label(self) -> str:
        return self.module.name if self.module_id else ""


class AttendanceAlert(models.Model):
    """Alerte de seuil. Cle de deduplication unique pour eviter les doublons."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attendance_alerts",
        verbose_name="etudiant",
    )
    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.CASCADE,
        related_name="attendance_alerts",
        verbose_name="module",
    )
    level = models.CharField("niveau", max_length=32, choices=ALERT_LEVEL_CHOICES)
    audience = models.CharField("destinataire", max_length=16, choices=ALERT_AUDIENCE_CHOICES)
    unjustified_count = models.PositiveIntegerField(default=0)
    justified_count = models.PositiveIntegerField(default=0)
    threshold_value = models.PositiveIntegerField(default=0)
    dedupe_key = models.CharField("cle de deduplication", max_length=200, unique=True)
    message = models.TextField(blank=True, default="")
    notification_reference = models.CharField(max_length=100, blank=True, default="")
    delivered = models.BooleanField(default=False)
    review_status = models.CharField(
        "statut de revue",
        max_length=12,
        choices=ALERT_REVIEW_STATUS_CHOICES,
        default=AlertReviewStatus.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_alerts_reviewed",
        verbose_name="revu par",
    )
    reviewed_at = models.DateTimeField("revu le", null=True, blank=True)
    review_reason = models.TextField("motif de decision", blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "alerte de presence"
        verbose_name_plural = "alertes de presence"
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.level} {self.student_id}/{self.module_id}"

    @property
    def module_label(self) -> str:
        return self.module.name if self.module_id else ""


class ExclusionCase(models.Model):
    """Exclusion d'examen : proposition N1 puis decision N2."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exclusion_cases",
        verbose_name="etudiant",
    )
    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.PROTECT,
        related_name="exclusion_cases",
        verbose_name="module",
    )
    group_label = models.CharField("groupe", max_length=150, blank=True, default="")
    status = models.CharField(
        "statut",
        max_length=12,
        choices=EXCLUSION_STATUS_CHOICES,
        default=ExclusionStatus.PROPOSED,
    )
    reason = models.TextField("motif")
    proposed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="exclusions_proposed",
        verbose_name="propose par",
    )
    proposed_at = models.DateTimeField("propose le", default=timezone.now)
    total_sessions = models.PositiveIntegerField(default=0)
    absent_count = models.PositiveIntegerField(default=0)
    justified_count = models.PositiveIntegerField(default=0)
    unjustified_count = models.PositiveIntegerField(default=0)
    attendance_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exclusions_decided",
        verbose_name="decide par",
    )
    decided_at = models.DateTimeField("decide le", null=True, blank=True)
    decision_reason = models.TextField("motif de la decision", blank=True, default="")
    reference = models.CharField("reference", max_length=32, unique=True)
    verification_token = models.CharField("jeton de verification", max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "dossier d'exclusion"
        verbose_name_plural = "dossiers d'exclusion"
        ordering = ("-created_at",)
        constraints = [
            # Une seule proposition en attente par (etudiant, module), garantie
            # par la base meme en cas de propositions simultanees.
            models.UniqueConstraint(
                fields=["student", "module"],
                condition=models.Q(status=ExclusionStatus.PROPOSED),
                name="uniq_pending_exclusion_per_student_module",
            )
        ]

    def __str__(self) -> str:
        return f"{self.reference} ({self.status})"

    @property
    def module_label(self) -> str:
        return self.module.name if self.module_id else ""


class ProgresSync(models.Model):
    """Suivi de synchronisation d'une absence finalisee vers PROGRES."""

    record = models.OneToOneField(
        AttendanceRecord, on_delete=models.CASCADE, related_name="progres_sync"
    )
    idempotency_key = models.CharField(max_length=120, unique=True)
    status = models.CharField(
        max_length=10, choices=PROGRES_SYNC_STATUS_CHOICES, default=ProgresSyncStatus.PENDING
    )
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default="")
    external_id = models.CharField(max_length=100, blank=True, default="")
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "synchronisation PROGRES"
        verbose_name_plural = "synchronisations PROGRES"
        ordering = ("-updated_at",)

    def __str__(self) -> str:
        return f"{self.idempotency_key} ({self.status})"


class ModuleAbsencePolicy(models.Model):
    """RG-11 : reglage N1 du comptage des absences, par module.

    Absente = reglage par defaut (module comptabilise, CM non comptes, seuil 5).
    Une ligne n'est creee que lorsque N1 modifie explicitement le reglage.
    """

    module = models.OneToOneField(
        "academic_structure.Module",
        on_delete=models.CASCADE,
        related_name="absence_policy",
        verbose_name="module",
    )
    counts_toward_threshold = models.BooleanField(
        "compte dans le seuil",
        default=True,
        help_text="Si faux, les absences de ce module n'alimentent jamais le seuil.",
    )
    cm_counted = models.BooleanField(
        "absences en CM comptees",
        default=False,
        help_text="RG-11 : par defaut les absences en cours magistral ne comptent pas.",
    )
    threshold = models.PositiveSmallIntegerField(
        "seuil d'absences",
        default=5,
        help_text="RG-12 : avertissement a la Nieme absence comptee, alerte au-dela.",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="modifie par",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "reglage de comptage des absences"
        verbose_name_plural = "reglages de comptage des absences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(threshold__gte=1), name="absence_policy_threshold_positive"
            )
        ]

    def __str__(self) -> str:
        return f"Reglage absences {self.module_id} (seuil {self.threshold})"

    def counts(self, session_type: str) -> bool:
        """Vrai si une absence de ce type de seance alimente le seuil."""
        if not self.counts_toward_threshold:
            return False
        if session_type == "CM" and not self.cm_counted:
            return False
        return True
