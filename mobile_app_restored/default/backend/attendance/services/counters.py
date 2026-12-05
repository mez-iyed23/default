"""M4 - Calcul automatique des absences justifiees / non justifiees.

Les compteurs sont toujours recalcules depuis les enregistrements source
(jamais incrementes), ce qui rend le calcul idempotent et empeche tout
double comptage.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from django.db import IntegrityError, transaction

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


def _lock_counter(student_id: int, module_id: int) -> None:
    """Verrouille la ligne compteur (etudiant, module), en la creant au besoin.

    Deux recalculs concurrents du meme couple (ex. cloture simultanee de deux
    feuilles du meme module) s'executent ainsi l'un apres l'autre : le second
    attend la validation du premier puis relit les enregistrements, ce qui
    evite d'ecrire un compteur calcule sur une vue incomplete.
    """
    lookup = AbsenceCounter.objects.filter(student_id=student_id, module_id=module_id)
    if not lookup.exists():
        try:
            with transaction.atomic():
                AbsenceCounter.objects.create(student_id=student_id, module_id=module_id)
        except IntegrityError:
            pass  # cree en parallele par une autre transaction
    lookup.select_for_update().values_list("pk").get()


def recalculate(student_id: int, module_id: int, *, policy=None) -> AbsenceCounter:
    """Recalcule le compteur d'un etudiant pour un module donne.

    ``counted_unjustified_count`` applique le reglage N1 du module (RG-11) :
    module non comptabilise ou absence en CM non comptee => exclu du seuil.
    """
    from .policy import policy_for

    if policy is None:
        policy = policy_for(module_id)
    with transaction.atomic():
        # Le verrou doit preceder la lecture des enregistrements (READ COMMITTED :
        # la requete suivante voit tout ce qui a ete valide avant l'obtention).
        _lock_counter(student_id, module_id)
        records = list(
            AttendanceRecord.objects.filter(
                student_id=student_id, attendance_session__module_id=module_id
            )
            .select_related("justification", "attendance_session")
            .order_by("marked_at", "pk")
        )

        total = present = absent = justified = unjustified = pending = counted = 0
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
                    if policy.counts(record.attendance_session.session_type):
                        counted += 1
            if record.absence_state != state:
                record.absence_state = state
                changed.append(record)
            total += 1

        if changed:
            AttendanceRecord.objects.bulk_update(changed, ["absence_state"])

        rate = Decimal(0)
        absence_rate = Decimal(0)
        if total:
            rate = (Decimal(present) * Decimal(100) / Decimal(total)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            absence_rate = (Decimal(absent) * Decimal(100) / Decimal(total)).quantize(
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
                "counted_unjustified_count": counted,
                "pending_count": pending,
                "attendance_rate": rate,
                "absence_rate": absence_rate,
            },
        )
        return counter


def recalculate_student(student_id: int) -> list[AbsenceCounter]:
    module_ids = (
        AttendanceRecord.objects.filter(student_id=student_id)
        .values_list("attendance_session__module_id", flat=True)
        .distinct()
    )
    return [recalculate(student_id, module_id) for module_id in sorted(set(module_ids))]


def recalculate_students(student_ids: Iterable[int], module_id: int) -> list[AbsenceCounter]:
    """Recalcule uniquement les compteurs des etudiants indiques pour un module.

    A la cloture d'une feuille, seuls les inscrits de cette feuille voient
    leurs compteurs changer : inutile de recalculer tout le module.
    """
    from .policy import policy_for

    policy = policy_for(module_id)
    return [
        recalculate(student_id, module_id, policy=policy)
        for student_id in sorted(set(student_ids))
    ]


def recalculate_module(module_id: int) -> list[AbsenceCounter]:
    from .policy import policy_for

    student_ids = (
        AttendanceRecord.objects.filter(attendance_session__module_id=module_id)
        .values_list("student_id", flat=True)
        .distinct()
    )
    policy = policy_for(module_id)
    # Ordre stable des verrous pour eviter les interblocages entre recalculs.
    return [
        recalculate(student_id, module_id, policy=policy)
        for student_id in sorted(set(student_ids))
    ]
