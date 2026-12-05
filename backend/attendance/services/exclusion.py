"""B2 - Workflow d'exclusion d'examen : proposition N1 puis decision N2."""
from __future__ import annotations

import uuid

from academic_structure.models import Module
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from authorization.models import UserRole

from ..constants import ExclusionStatus
from ..models import AbsenceCounter, AttendanceRecord, ExclusionCase
from ..notifications import notify
from ..permissions import FACULTY_ROLES, REVIEW_ROLES, display_name, has_scoped_role
from .audit import log
from .pdf import build as build_pdf

REFERENCE_ATTEMPTS = 3


def _already_proposed() -> ValidationError:
    return ValidationError(
        {"detail": "Une proposition d'exclusion est deja en attente pour ce module."},
        code="EXCLUSION_ALREADY_PROPOSED",
    )


def _next_reference() -> str:
    year = timezone.localdate().year
    prefix = f"EXC-{year}-"
    last = ExclusionCase.objects.filter(reference__startswith=prefix).order_by("-id").first()
    sequence = 1
    if last is not None:
        try:
            sequence = int(last.reference.rsplit("-", 1)[1]) + 1
        except (IndexError, ValueError):
            sequence = ExclusionCase.objects.filter(reference__startswith=prefix).count() + 1
    return f"{prefix}{sequence:04d}"


def verify_url(token: str) -> str:
    base = str(getattr(settings, "ATTENDANCE_VERIFY_BASE_URL", "") or "").rstrip("/")
    path = f"/api/v1/attendance/exclusions/verify/{token}/"
    return f"{base}{path}" if base else path


def attendance_history(*, student_id: int, module_id: int, limit: int = 120) -> list[dict]:
    """Historique reel de presence de l'etudiant sur le module (lecture seule)."""
    records = (
        AttendanceRecord.objects.filter(
            student_id=student_id, attendance_session__module_id=module_id
        )
        .select_related("attendance_session")
        .order_by("-attendance_session__session_date", "-attendance_session__slot")[:limit]
    )
    return [
        {
            "id": record.pk,
            "date": record.attendance_session.session_date.isoformat(),
            "slot": record.attendance_session.slot,
            "status": record.status,
            "status_label": record.get_status_display(),
            "absence_state": record.absence_state,
            "absence_state_label": record.get_absence_state_display(),
            "method": record.method,
        }
        for record in records
    ]


def preview(*, reviewer, student_id: int, module_id: int) -> dict:
    """Dossier prepare pour le departement : identite, compteurs et historique reel."""
    module = _module_or_400(module_id)
    program = module.teaching_unit.program
    if not has_scoped_role(reviewer, REVIEW_ROLES, program):
        raise PermissionDenied(
            "Seul le departement (N1) du parcours peut instruire une exclusion."
        )
    from authentication.models import User

    student = User.objects.filter(pk=student_id).first()
    if student is None:
        raise ValidationError({"student_id": ["Etudiant introuvable."]})
    counter = AbsenceCounter.objects.filter(student_id=student_id, module=module).first()
    return {
        "student": {
            "id": student.pk,
            "matricule": getattr(student, "matricule", ""),
            "name": display_name(student),
        },
        "module": {
            "id": module.pk,
            "code": getattr(module, "full_code", "") or module.code,
            "name": module.name,
        },
        "summary": {
            "total_sessions": getattr(counter, "total_sessions", 0),
            "absent_count": getattr(counter, "absent_count", 0),
            "justified_count": getattr(counter, "justified_count", 0),
            "unjustified_count": getattr(counter, "unjustified_count", 0),
            "attendance_rate": str(getattr(counter, "attendance_rate", 0)),
        },
        "history": attendance_history(student_id=student_id, module_id=module.pk),
    }


def _faculty_recipients(program) -> list:
    """Comptes N2 (doyen) competents pour le parcours de l'etudiant."""
    grants = UserRole.objects.filter(role__code="N2", is_active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    )
    grants = grants.filter(
        Q(faculty_id=program.department.faculty_id)
        | Q(department_id=program.department_id)
        | Q(program_id=program.pk)
        | Q(department__isnull=True, faculty__isnull=True, program__isnull=True)
    )
    recipients = []
    seen = set()
    for grant in grants.select_related("user"):
        if grant.user_id in seen or not grant.user.is_active:
            continue
        seen.add(grant.user_id)
        recipients.append(grant.user)
    return recipients


def _module_or_400(module_id) -> Module:
    module = (
        Module.objects.select_related("teaching_unit__program__department__faculty")
        .filter(pk=module_id)
        .first()
    )
    if module is None:
        raise ValidationError({"module_id": ["Module introuvable."]})
    return module


def propose(
    *,
    reviewer,
    student_id: int,
    module_id: int,
    reason: str,
    group_label: str = "",
    request=None,
) -> ExclusionCase:
    module = _module_or_400(module_id)
    program = module.teaching_unit.program
    if not has_scoped_role(reviewer, REVIEW_ROLES, program):
        raise PermissionDenied(
            "Seul le departement (N1) du parcours peut proposer une exclusion."
        )
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise ValidationError({"reason": ["Merci de preciser le motif de l'exclusion."]})

    counter = AbsenceCounter.objects.filter(student_id=student_id, module=module).first()
    if counter is None or counter.total_sessions == 0:
        raise ValidationError(
            {"detail": "Aucune absence enregistree pour cet etudiant sur ce module."}
        )

    def pending_exists() -> bool:
        return ExclusionCase.objects.filter(
            student_id=student_id, module=module, status=ExclusionStatus.PROPOSED
        ).exists()

    if pending_exists():
        raise _already_proposed()

    case = None
    for _attempt in range(REFERENCE_ATTEMPTS):
        try:
            # Point de sauvegarde : la contrainte d'unicite (proposition en
            # attente, reference) est la garantie finale en cas de concurrence.
            with transaction.atomic():
                case = ExclusionCase.objects.create(
                    student_id=student_id,
                    module=module,
                    group_label=(group_label or "")[:150],
                    status=ExclusionStatus.PROPOSED,
                    reason=reason,
                    proposed_by=reviewer,
                    proposed_at=timezone.now(),
                    total_sessions=counter.total_sessions,
                    absent_count=counter.absent_count,
                    justified_count=counter.justified_count,
                    unjustified_count=counter.unjustified_count,
                    attendance_rate=counter.attendance_rate,
                    reference=_next_reference(),
                    verification_token=uuid.uuid4().hex,
                )
            break
        except IntegrityError:
            if pending_exists():
                raise _already_proposed()
            # Reference deja attribuee par une proposition concurrente : on retente.
    if case is None:
        raise ValidationError(
            {"detail": "Impossible d'attribuer une reference, merci de reessayer."}
        )

    # Transmission au doyen : le dossier ne peut lui parvenir qu'apres la
    # revue du departement (aucune creation directe cote N2).
    for recipient in _faculty_recipients(program):
        notify(
            recipient,
            "Dossier d'exclusion transmis",
            f"Le departement a transmis le dossier {case.reference} pour "
            f"{display_name(case.student)} (module {module.name}). "
            f"Motif : {reason}",
            data={"reference": case.reference, "status": case.status},
            level="warning",
            target_id=case.reference,
        )

    log(
        reviewer,
        "EXCLUSION_PROPOSED",
        target=case,
        request=request,
        student_id=student_id,
        module_id=module.pk,
    )
    return case


def decide(
    *,
    reviewer,
    case_id: int,
    action: str,
    reason: str = "",
    request=None,
    now=None,
) -> ExclusionCase:
    normalized = str(action or "").strip().upper()
    if normalized in ("CONFIRM", "CONFIRMED", "CONFIRMER"):
        target_status = ExclusionStatus.CONFIRMED
    elif normalized in ("REJECT", "REJECTED", "REJETER"):
        target_status = ExclusionStatus.REJECTED
    else:
        raise ValidationError({"action": ["Valeur attendue : CONFIRM ou REJECT."]})

    reason = (reason or "").strip()
    if target_status == ExclusionStatus.REJECTED and not reason:
        raise ValidationError({"reason": ["Le motif de rejet est obligatoire."]})

    with transaction.atomic():
        return _decide_locked(
            reviewer=reviewer,
            case_id=case_id,
            target_status=target_status,
            reason=reason,
            request=request,
            now=now,
        )


def _decide_locked(*, reviewer, case_id, target_status, reason, request, now):
    # Verrou : une seule decision N2 par dossier, meme en cas de double clic
    # ou de deux decideurs simultanes.
    case = (
        ExclusionCase.objects.select_for_update(of=("self",))
        .select_related(
            "student",
            "proposed_by",
            "module",
            "module__teaching_unit__program__department__faculty",
        )
        .filter(pk=case_id)
        .first()
    )
    if case is None:
        raise NotFound("Dossier d'exclusion introuvable.")

    program = case.module.teaching_unit.program
    if not has_scoped_role(reviewer, FACULTY_ROLES, program):
        raise PermissionDenied(
            "Seule la faculte (N2) du parcours peut confirmer ou rejeter une exclusion."
        )
    if case.status != ExclusionStatus.PROPOSED:
        raise ValidationError(
            {"detail": "Ce dossier a deja fait l'objet d'une decision."},
            code="EXCLUSION_ALREADY_DECIDED",
        )

    case.status = target_status
    case.decided_by = reviewer
    case.decided_at = now or timezone.now()
    case.decision_reason = reason
    case.save(
        update_fields=["status", "decided_by", "decided_at", "decision_reason", "updated_at"]
    )

    module = case.module_label or case.module_id
    if target_status == ExclusionStatus.CONFIRMED:
        message = (
            f"Exclusion d'examen {case.reference} confirmee pour le module {module}. "
            f"Motif : {reason or case.reason}"
        )
        level = "error"
    else:
        message = (
            f"Proposition d'exclusion {case.reference} rejetee pour le module {module}. "
            f"Motif : {reason}"
        )
        level = "info"
    notify(
        case.student,
        "Decision d'exclusion d'examen",
        message,
        data={"reference": case.reference, "status": target_status},
        level=level,
        target_id=case.reference,
    )
    notify(
        case.proposed_by,
        "Decision d'exclusion d'examen",
        f"{display_name(reviewer) or 'La faculte'} a traite le dossier "
        f"{case.reference} : {target_status}.",
        data={"reference": case.reference, "status": target_status},
        target_id=case.reference,
    )

    log(
        reviewer,
        "EXCLUSION_DECIDED",
        target=case,
        request=request,
        decision=target_status,
        reason=reason,
    )
    return case


def get_by_token(token: str) -> ExclusionCase | None:
    return ExclusionCase.objects.filter(verification_token=token).first()


def document_pdf(case: ExclusionCase) -> bytes:
    lines = [
        f"Reference : {case.reference}",
        f"Statut : {case.status}",
        "",
        f"Etudiant : {display_name(case.student)}",
        f"Module : {case.module_label or case.module_id}",
        f"Groupe : {case.group_label or '-'}",
        "",
        f"Seances : {case.total_sessions}   Absences : {case.absent_count}   "
        f"Justifiees : {case.justified_count}   Non justifiees : {case.unjustified_count}",
        f"Taux de presence : {case.attendance_rate} %",
        "-",
        f"Motif de la proposition : {case.reason}",
        f"Propose par : {display_name(case.proposed_by)} le {case.proposed_at:%d/%m/%Y %H:%M}",
        f"Decision : {case.status}",
        f"Motif de la decision : {case.decision_reason or '-'}",
        (
            f"Decide par : {display_name(case.decided_by)} le {case.decided_at:%d/%m/%Y %H:%M}"
            if case.decided_by
            else "Decide par : en attente de la faculte (N2)"
        ),
        "",
        "Verification du document :",
        verify_url(case.verification_token),
    ]
    return build_pdf(
        "Decision d'exclusion d'examen", lines, qr_data=verify_url(case.verification_token)
    )
