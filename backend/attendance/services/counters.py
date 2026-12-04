"""M4 - Calcul automatique des absences justifiees / non justifiees.

Les compteurs sont toujours recalcules depuis les enregistrements source
(jamais incrementes), ce qui rend le calcul idempotent et empeche tout
double comptage.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from django.db import transaction

from ..constants import AbsenceState, AttendanceStatus, JustificationStatus
from ..models import AbsenceCounter, AttendanceRecord


def _state_for(record: AttendanceRecord) -> str:
    if record.status != AttendanceStatus.ABSENT:
        return AbsenceState.NONE
    justification = getattr(record, "justification", None)
    if justification is None:
        return AbsenceState.UNJUSTIFIED
    if justification.status == JustificationStatus.ACCEPTED:
        return AbsenceState.JUSTIFIED
    if justification.status == JustificationStatus.PENDING:
        return AbsenceState.PENDING
    return AbsenceState.UNJUSTIFIED


def recalculate(student_id: int, module_id: int) -> AbsenceCounter:
    """Recalcule le compteur d'un etudiant pour un module donne."""
    with transaction.atomic():
        records = list(
            AttendanceRecord.objects.filter(
                student_id=student_id, attendance_session__module_id=module_id
            )
            .select_related("justification", "attendance_session")
            .order_by("marked_at", "pk")
        )

        total = present = absent = justified = unjustified = pending = 0
        changed: list[AttendanceRecord] = []
        program_id = None

        for record in records:
            program_id = record.attendance_session.program_id
            state = _state_for(record)
            if record.status == AttendanceStatus.PRESENT:
                present += 1
            else:
                absent += 1
                if state == AbsenceState.JUSTIFIED:
                    justified += 1
                elif state == AbsenceState.PENDING:
                    pending += 1
                else:
                    unjustified += 1
            if record.absence_state != state:
                record.absence_state = state
                changed.append(record)
            total += 1

        if changed:
            AttendanceRecord.objects.bulk_update(changed, ["absence_state"])

        rate = Decimal(0)
        if total:
            rate = (Decimal(present) * Decimal(100) / Decimal(total)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

        counter, _ = AbsenceCounter.objects.update_or_create(
            student_id=student_id,
            module_id=module_id,
            defaults={
                "program_id": program_id,
                "total_sessions": total,
                "present_count": present,
                "absent_count": absent,
                "justified_count": justified,
                "unjustified_count": unjustified,
                "pending_count": pending,
                "attendance_rate": rate,
            },
        )
        return counter


def recalculate_student(student_id: int) -> list[AbsenceCounter]:
    module_ids = (
        AttendanceRecord.objects.filter(student_id=student_id)
        .values_list("attendance_session__module_id", flat=True)
        .distinct()
    )
    return [recalculate(student_id, module_id) for module_id in module_ids]


def recalculate_students(student_ids: Iterable[int], module_id: int) -> list[AbsenceCounter]:
    """Recalcule uniquement les compteurs des etudiants indiques pour un module.

    A la cloture d'une feuille, seuls les inscrits de cette feuille voient
    leurs compteurs changer : inutile de recalculer tout le module.
    """
    return [recalculate(student_id, module_id) for student_id in sorted(set(student_ids))]


def recalculate_module(module_id: int) -> list[AbsenceCounter]:
    student_ids = (
        AttendanceRecord.objects.filter(attendance_session__module_id=module_id)
        .values_list("student_id", flat=True)
        .distinct()
    )
    return [recalculate(student_id, module_id) for student_id in student_ids]
