"""M3 - Justificatifs d'absence : depot etudiant et instruction N1."""
from __future__ import annotations

from datetime import datetime, time, timedelta

import os

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from ..constants import AbsenceState, AttendanceStatus, JustificationStatus
from ..exceptions import DeadlinePassed, InvalidJustificationFile
from ..models import AttendanceRecord, Justification
from ..notifications import notify
from ..permissions import REVIEW_ROLES, has_scoped_role
from .alerts import evaluate
from .audit import log
from .counters import recalculate

PDF_MAGIC = b"%PDF-"
JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
DEFAULT_DEADLINE_DAYS = 3
DEFAULT_MAX_BYTES = 5 * 1024 * 1024
MAX_REASON_LENGTH = 2000
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def _already_submitted() -> ValidationError:
    return ValidationError(
        {"detail": "Un justificatif a deja ete depose pour cette absence."},
        code="JUSTIFICATION_EXISTS",
    )


def _safe_filename(name: str) -> str:
    """Nom d'origine reduit a son nom de base (aucun chemin client conserve)."""
    base = os.path.basename(str(name or "").replace("\\", "/")).strip()
    return (base or "justificatif.pdf")[:255]


#: RG-01 : semaine universitaire dimanche-jeudi ; vendredi et samedi sont chomes.
WEEKEND_WEEKDAYS = (4, 5)


def add_working_days(start, days: int):
    """Ajoute ``days`` jours ouvres (vendredi / samedi ignores)."""
    remaining = max(0, int(days))
    current = start
    while remaining:
        current += timedelta(days=1)
        if current.weekday() not in WEEKEND_WEEKDAYS:
            remaining -= 1
    return current


def deadline_for(record: AttendanceRecord) -> datetime:
    """Date limite : 3 jours **ouvres** apres l'absence (CDC M2, configurable)."""
    days = int(
        getattr(settings, "ATTENDANCE_JUSTIFICATION_DEADLINE_DAYS", DEFAULT_DEADLINE_DAYS) or 3
    )
    absence_date = record.attendance_session.session_date
    limit_date = add_working_days(absence_date, days)
    naive = datetime.combine(limit_date, time(23, 59, 59))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _validate_document(document) -> None:
    if document is None:
        raise InvalidJustificationFile("Le justificatif (PDF ou photo) est obligatoire.")
    name = str(getattr(document, "name", "") or "")
    lower = name.lower()
    ext = "." + lower.rsplit(".", 1)[-1] if "." in lower else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidJustificationFile("Format non accept?. Utilisez un PDF ou une photo (JPG, PNG, WEBP).")
    max_bytes = int(
        getattr(settings, "ATTENDANCE_MAX_JUSTIFICATION_BYTES", DEFAULT_MAX_BYTES)
        or DEFAULT_MAX_BYTES
    )
    size = int(getattr(document, "size", 0) or 0)
    if size <= 0:
        raise InvalidJustificationFile("Le fichier est vide.")
    if size > max_bytes:
        raise InvalidJustificationFile(
            f"Le fichier depasse la taille maximale ({max_bytes // (1024 * 1024)} Mo)."
        )
    head = document.read(12)
    try:
        document.seek(0)
    except Exception:  # pragma: no cover - defensive
        pass
    if ext == ".pdf":
        if not head.startswith(PDF_MAGIC):
            raise InvalidJustificationFile("Le fichier n'est pas un PDF valide.")
        return
    is_jpeg = head.startswith(JPEG_MAGIC)
    is_png = head.startswith(PNG_MAGIC)
    is_webp = head.startswith(b"RIFF") and b"WEBP" in head[:12]
    is_heic = ext in {".heic", ".heif"}
    if not (is_jpeg or is_png or is_webp or is_heic):
        raise InvalidJustificationFile("La photo du justificatif est invalide ou illisible.")


def submit(
    *,
    student,
    record_id: int,
    reason: str,
    document,
    request=None,
    now=None,
) -> Justification:
    moment = now or timezone.now()
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise ValidationError({"reason": ["Merci de preciser le motif (5 caracteres minimum)."]})

    if len(reason) > MAX_REASON_LENGTH:
        raise ValidationError(
            {"reason": [f"Le motif ne doit pas depasser {MAX_REASON_LENGTH} caracteres."]}
        )

    with transaction.atomic():
        # Verrou sur l'absence : deux depots simultanes ne peuvent pas passer
        # tous les deux le controle d'unicite.
        record = (
            AttendanceRecord.objects.select_for_update(of=("self",))
            .select_related("attendance_session", "attendance_session__module")
            .filter(pk=record_id)
            .first()
        )
        if record is None:
            raise NotFound("Absence introuvable.")
        if record.student_id != getattr(student, "pk", None):
            raise PermissionDenied("Vous ne pouvez justifier que vos propres absences.")
        if record.status != AttendanceStatus.ABSENT:
            raise ValidationError(
                {"detail": "Cette seance est une presence, aucun justificatif n'est attendu."}
            )
        if Justification.objects.filter(record=record).exists():
            raise _already_submitted()

        deadline = deadline_for(record)
        if moment > deadline:
            raise DeadlinePassed()

        _validate_document(document)

        try:
            with transaction.atomic():
                justification = Justification.objects.create(
                    record=record,
                    student=student,
                    reason=reason,
                    document=document,
                    original_filename=_safe_filename(getattr(document, "name", "")),
                    status=JustificationStatus.PENDING,
                    submitted_at=moment,
                    deadline_at=deadline,
                )
        except IntegrityError as exc:
            raise _already_submitted() from exc
        record.absence_state = AbsenceState.PENDING
        record.save(update_fields=["absence_state", "updated_at"])

        counter = recalculate(record.student_id, record.attendance_session.module_id)
        evaluate(counter)

    log(
        student,
        "JUSTIFICATION_SUBMITTED",
        target=justification,
        request=request,
        record_id=record.pk,
    )
    return justification


def decide(
    *,
    reviewer,
    justification_id: int,
    action: str,
    reason: str = "",
    request=None,
    now=None,
) -> Justification:
    """Decision N1 : acceptation ou rejet motive, puis recalcul et notification."""
    normalized = str(action or "").strip().upper()
    if normalized in ("ACCEPT", "ACCEPTED", "ACCEPTER", "APPROVE", "APPROVED", "APPROUVER"):
        target_status = JustificationStatus.ACCEPTED
    elif normalized in ("REJECT", "REJECTED", "REJETER"):
        target_status = JustificationStatus.REJECTED
    else:
        raise ValidationError({"action": ["Valeur attendue : ACCEPT/APPROVE ou REJECT."]})

    reason = (reason or "").strip()
    if target_status == JustificationStatus.REJECTED and not reason:
        raise ValidationError({"reason": ["Le motif de rejet est obligatoire."]})

    with transaction.atomic():
        return _decide_locked(
            reviewer=reviewer,
            justification_id=justification_id,
            target_status=target_status,
            reason=reason,
            request=request,
            now=now,
        )


def _decide_locked(*, reviewer, justification_id, target_status, reason, request, now):
    # Verrou : deux membres du departement ne peuvent pas statuer en meme
    # temps (double decision, double notification).
    justification = (
        Justification.objects.select_for_update(of=("self",))
        .select_related(
            "record",
            "record__student",
            "record__attendance_session",
            "record__attendance_session__module",
            "record__attendance_session__program__department__faculty",
            "record__attendance_session__teacher",
            "student",
        )
        .filter(pk=justification_id)
        .first()
    )
    if justification is None:
        raise NotFound("Justificatif introuvable.")

    session = justification.record.attendance_session
    if not has_scoped_role(reviewer, REVIEW_ROLES, session.program):
        raise PermissionDenied(
            "Seul le departement (N1) du parcours peut instruire ce justificatif."
        )
    if justification.status != JustificationStatus.PENDING:
        raise ValidationError(
            {"detail": "Ce justificatif a deja ete traite."},
            code="JUSTIFICATION_ALREADY_DECIDED",
        )

    moment = now or timezone.now()
    justification.status = target_status
    justification.decided_by = reviewer
    justification.decided_at = moment
    justification.rejection_reason = (
        reason if target_status == JustificationStatus.REJECTED else ""
    )
    justification.save(
        update_fields=["status", "decided_by", "decided_at", "rejection_reason"]
    )

    record = justification.record
    record.absence_state = (
        AbsenceState.JUSTIFIED
        if target_status == JustificationStatus.ACCEPTED
        else AbsenceState.UNJUSTIFIED
    )
    record.save(update_fields=["absence_state", "updated_at"])

    counter = recalculate(record.student_id, session.module_id)
    evaluate(counter)

    module = session.module_label or session.module_id
    if target_status == JustificationStatus.ACCEPTED:
        message = (
            f"Votre justificatif pour le module {module} a ete accepte. "
            "L'absence est justifiee."
        )
        level = "success"
    else:
        message = f"Votre justificatif pour le module {module} a ete rejete. Motif : {reason}"
        level = "warning"
    notify(
        justification.student,
        "Decision de justificatif",
        message,
        data={"module_id": session.module_id, "status": target_status},
        level=level,
        target_id=session.module_id,
    )
    teacher = session.teacher
    if teacher is not None and teacher.pk != justification.student_id:
        notify(
            teacher,
            "Decision de justificatif",
            f"Le justificatif de {record.matricule} ({module}) est desormais {target_status}.",
            data={"module_id": session.module_id, "status": target_status},
            target_id=session.module_id,
        )

    log(
        reviewer,
        "JUSTIFICATION_DECIDED",
        target=justification,
        request=request,
        decision=target_status,
        reason=reason,
    )
    return justification
