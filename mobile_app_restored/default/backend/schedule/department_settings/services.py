"""CDC M0 : parametrage du departement par N1 (RG-02, RG-15, RG-18).

Un departement sans parametrage suit les valeurs par defaut du CDC
(``schedule.constants``) : ce module expose des fonctions ``effective_*``
qui retournent toujours une valeur utilisable, parametree ou par defaut,
pour que le reste de l'application (grille, conflits, charges, editions) ne
connaisse jamais la difference. Rien ici ne duplique une regle : les memes
contraintes (chevauchement de pause, ordre des creneaux) s'appliquent que la
grille soit celle du CDC ou celle saisie par N1.
"""
from __future__ import annotations

from datetime import time
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic_structure.models import AcademicYear, Department
from authorization.services import has_any_role
from core.exceptions import PermissionDeniedError

from .. import events
from ..constants import (
    ADMIN_ROLES,
    GRADE_WEEKLY_REFERENCE,
    LUNCH_BREAK,
    RAMADAN_TIME_SLOTS,
    TIME_SLOTS,
    TeacherGrade,
    WORKLOAD_WEIGHTS,
)
from ..models import DepartmentSettings, DepartmentTimeSlot, GradeReferenceLoad

GRID_NORMAL = DepartmentTimeSlot.Grid.NORMAL
GRID_RAMADAN = DepartmentTimeSlot.Grid.RAMADAN


# --------------------------------------------------------------------------- lecture / permissions
def ensure_department_admin(actor, department: Department) -> None:
    """N1 du departement, N2 de sa faculte, N3 ou superutilisateur (RG-03 : « le chef
    de departement gere... les specialites de son departement uniquement »)."""
    if getattr(actor, "is_superuser", False):
        return
    allowed = has_any_role(actor, ADMIN_ROLES, department=department, faculty=department.faculty)
    if not allowed:
        raise PermissionDeniedError("Ce departement ne fait pas partie de votre perimetre.")


def get_settings(department_id, academic_year_id) -> DepartmentSettings | None:
    if not department_id or not academic_year_id:
        return None
    return (
        DepartmentSettings.objects.filter(department_id=department_id, academic_year_id=academic_year_id)
        .prefetch_related("time_slots", "grade_references")
        .first()
    )


def effective_break(department_id=None, academic_year_id=None) -> tuple[str, str]:
    """RG-02 : (debut, fin) de la pause ; defaut CDC si non parametre."""
    config = get_settings(department_id, academic_year_id)
    if config is None:
        return LUNCH_BREAK
    start = config.break_start
    end = _add_minutes(start, config.break_duration_minutes)
    return start.strftime("%H:%M"), end.strftime("%H:%M")


def effective_slots(department_id=None, academic_year_id=None, *, grid: str = GRID_NORMAL) -> tuple[tuple[str, str], ...]:
    """RG-02 : creneaux (debut, fin) de la grille demandee ; defaut CDC si non parametre."""
    config = get_settings(department_id, academic_year_id)
    if config is None:
        return TIME_SLOTS if grid == GRID_NORMAL else RAMADAN_TIME_SLOTS
    rows = [slot for slot in config.time_slots.all() if slot.grid == grid]
    if not rows:
        return TIME_SLOTS if grid == GRID_NORMAL else RAMADAN_TIME_SLOTS
    rows.sort(key=lambda slot: slot.index)
    return tuple((slot.start_time.strftime("%H:%M"), slot.end_time.strftime("%H:%M")) for slot in rows)


def effective_weights(department_id=None, academic_year_id=None) -> dict[str, float]:
    """RG-15 : ponderations TD/TP ; CM reste a 1,0 (fixe par la formule du CDC)."""
    config = get_settings(department_id, academic_year_id)
    if config is None:
        return dict(WORKLOAD_WEIGHTS)
    return {
        "CM": 1.0,
        "TD": float(config.workload_td_weight),
        "TP": float(config.workload_tp_weight),
    }


def effective_grade_reference(department_id=None, academic_year_id=None) -> dict[str, float]:
    """RG-18 : charge hebdomadaire de reference par grade ; defauts CDC completes
    par les valeurs saisies par N1 (une surcharge partielle ne perd pas les autres grades)."""
    reference = {grade: float(value) for grade, value in GRADE_WEEKLY_REFERENCE.items()}
    config = get_settings(department_id, academic_year_id)
    if config is not None:
        for row in config.grade_references.all():
            reference[row.grade] = float(row.weekly_reference)
    return reference


def payload(department: Department, academic_year: AcademicYear) -> dict:
    """Etat courant (parametre ou par defaut) pour l'ecran N1 et l'API."""
    config = get_settings(department.pk, academic_year.pk)
    start, end = effective_break(department.pk, academic_year.pk)
    return {
        "department": department.pk,
        "academic_year": academic_year.pk,
        "is_customized": config is not None,
        "break": {"start": start, "end": end, "duration_minutes": config.break_duration_minutes if config else _break_minutes()},
        "slots": {
            "NORMAL": [{"start": s, "end": e} for s, e in effective_slots(department.pk, academic_year.pk, grid=GRID_NORMAL)],
            "RAMADAN": [{"start": s, "end": e} for s, e in effective_slots(department.pk, academic_year.pk, grid=GRID_RAMADAN)],
        },
        "workload_weights": effective_weights(department.pk, academic_year.pk),
        "grade_reference": effective_grade_reference(department.pk, academic_year.pk),
        "updated_by": config.updated_by_id if config else None,
        "updated_at": config.updated_at.isoformat() if config else None,
    }


def _break_minutes() -> int:
    start = time.fromisoformat(LUNCH_BREAK[0])
    end = time.fromisoformat(LUNCH_BREAK[1])
    return (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)


def _add_minutes(value: time, minutes: int) -> time:
    total = value.hour * 60 + value.minute + int(minutes)
    total %= 24 * 60
    return time(total // 60, total % 60)


# --------------------------------------------------------------------------- validation
def _parse_time(value, field: str) -> time:
    if isinstance(value, time):
        return value
    try:
        return time.fromisoformat(str(value))
    except ValueError:
        raise ValidationError({field: ["Heure invalide (HH:MM)."]}) from None


def _parse_decimal(value, field: str, *, minimum=0) -> Decimal:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ValidationError({field: ["Valeur numerique invalide."]}) from None
    if number < minimum:
        raise ValidationError({field: [f"Doit etre superieur ou egal a {minimum}."]})
    return number


def _validate_slots(raw_slots, *, grid_label: str, break_start: time, break_end: time) -> list[tuple[time, time]]:
    if not raw_slots:
        raise ValidationError({f"slots_{grid_label.lower()}": ["Au moins un creneau est requis."]})
    parsed: list[tuple[time, time]] = []
    for index, slot in enumerate(raw_slots, start=1):
        start = _parse_time(slot.get("start"), f"slots_{grid_label.lower()}")
        end = _parse_time(slot.get("end"), f"slots_{grid_label.lower()}")
        if end <= start:
            raise ValidationError(
                {f"slots_{grid_label.lower()}": [f"Creneau #{index} : la fin doit suivre le debut."]}
            )
        if start < break_end and end > break_start:
            raise ValidationError(
                {
                    f"slots_{grid_label.lower()}": [
                        f"Creneau #{index} ({start:%H:%M}-{end:%H:%M}) chevauche la pause "
                        f"({break_start:%H:%M}-{break_end:%H:%M})."
                    ]
                }
            )
        parsed.append((start, end))
    ordered = sorted(parsed)
    for (prev_start, prev_end), (next_start, next_end) in zip(ordered, ordered[1:]):
        if next_start < prev_end:
            raise ValidationError(
                {f"slots_{grid_label.lower()}": ["Deux creneaux de la grille se chevauchent."]}
            )
    return parsed


def _validate_payload(data: dict) -> dict:
    break_start = _parse_time(data.get("break_start", LUNCH_BREAK[0]), "break_start")
    try:
        break_minutes = int(data.get("break_duration_minutes", 10))
    except (TypeError, ValueError):
        raise ValidationError({"break_duration_minutes": ["Doit etre un entier."]}) from None
    if break_minutes < 0:
        raise ValidationError({"break_duration_minutes": ["Doit etre positif."]})
    break_end = _add_minutes(break_start, break_minutes)

    slots_normal = data.get("slots_normal")
    slots_ramadan = data.get("slots_ramadan")
    parsed_normal = _validate_slots(slots_normal, grid_label="NORMAL", break_start=break_start, break_end=break_end)
    parsed_ramadan = (
        _validate_slots(slots_ramadan, grid_label="RAMADAN", break_start=break_start, break_end=break_end)
        if slots_ramadan
        else None
    )

    td_weight = _parse_decimal(data.get("workload_td_weight", 1), "workload_td_weight")
    tp_weight = _parse_decimal(data.get("workload_tp_weight", 0.5), "workload_tp_weight")

    grade_reference: dict[str, Decimal] = {}
    for grade, value in (data.get("grade_reference") or {}).items():
        if grade not in TeacherGrade.values:
            raise ValidationError({"grade_reference": [f"Grade inconnu : {grade}."]})
        grade_reference[grade] = _parse_decimal(value, "grade_reference")

    return {
        "break_start": break_start,
        "break_duration_minutes": break_minutes,
        "slots_normal": parsed_normal,
        "slots_ramadan": parsed_ramadan,
        "workload_td_weight": td_weight,
        "workload_tp_weight": tp_weight,
        "grade_reference": grade_reference,
    }


# --------------------------------------------------------------------------- ecriture
def upsert(*, actor, department: Department, academic_year: AcademicYear, data: dict, request=None) -> DepartmentSettings:
    """Cree ou met a jour le parametrage ; tout est horodate et motive (tracabilite CDC)."""
    ensure_department_admin(actor, department)
    payload_data = _validate_payload(data)

    with transaction.atomic():
        config, created = DepartmentSettings.objects.select_for_update().get_or_create(
            department=department,
            academic_year=academic_year,
            defaults={
                "break_start": payload_data["break_start"],
                "break_duration_minutes": payload_data["break_duration_minutes"],
                "workload_td_weight": payload_data["workload_td_weight"],
                "workload_tp_weight": payload_data["workload_tp_weight"],
                "updated_by": actor,
            },
        )
        before = {} if created else payload(department, academic_year)
        config.break_start = payload_data["break_start"]
        config.break_duration_minutes = payload_data["break_duration_minutes"]
        config.workload_td_weight = payload_data["workload_td_weight"]
        config.workload_tp_weight = payload_data["workload_tp_weight"]
        config.updated_by = actor
        config.save()

        config.time_slots.filter(grid=GRID_NORMAL).delete()
        DepartmentTimeSlot.objects.bulk_create(
            DepartmentTimeSlot(settings=config, grid=GRID_NORMAL, index=index, start_time=start, end_time=end)
            for index, (start, end) in enumerate(payload_data["slots_normal"], start=1)
        )
        config.time_slots.filter(grid=GRID_RAMADAN).delete()
        if payload_data["slots_ramadan"]:
            DepartmentTimeSlot.objects.bulk_create(
                DepartmentTimeSlot(settings=config, grid=GRID_RAMADAN, index=index, start_time=start, end_time=end)
                for index, (start, end) in enumerate(payload_data["slots_ramadan"], start=1)
            )

        if payload_data["grade_reference"]:
            for grade, value in payload_data["grade_reference"].items():
                GradeReferenceLoad.objects.update_or_create(
                    settings=config, grade=grade, defaults={"weekly_reference": value}
                )

        events.audit(
            "department_settings_updated" if not created else "department_settings_created",
            actor=actor,
            target=config,
            before=before,
            after=payload(department, academic_year),
            request=request,
        )
    return config
