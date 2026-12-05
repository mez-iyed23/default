"""Calendrier academique (CDC M1) : jours feries, vacances, Ramadan.

Regles appliquees cote serveur :
  * la semaine universitaire va du dimanche au jeudi (RG-01) ;
  * une seance ne peut pas tomber un vendredi / samedi ni pendant une periode
    bloquante (jour ferie, vacances) ;
  * une serie hebdomadaire saute les dates bloquees au lieu d'echouer ;
  * le Ramadan est signale mais n'interdit pas les seances.
"""
from __future__ import annotations

from datetime import date, time, timedelta

from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from core.exceptions import PermissionDeniedError

from .. import events
from ..constants import (
    ADMIN_ROLES,
    BLOCKING_CALENDAR_KINDS,
    LUNCH_BREAK,
    RAMADAN_TIME_SLOTS,
    TIME_SLOTS,
    WEEKEND_WEEKDAYS,
    WEEK_DAY_COUNT,
    WEEK_START_WEEKDAY,
    CalendarKind,
)
from ..models import AcademicCalendarEntry
from ..permissions import has_role


def ramadan_period(day: date, academic_year_id=None):
    """Periode de Ramadan couvrant ``day`` (ou None)."""
    return (
        entries(academic_year_id)
        .filter(kind=CalendarKind.RAMADAN, start_date__lte=day, end_date__gte=day)
        .first()
    )


def slot_grid(day: date | None = None, academic_year_id=None, department_id=None) -> list[dict]:
    """Grille horaire du departement (RG-02), ou celle du CDC a defaut.

    RG-02 : lorsque ``day`` tombe dans une periode de Ramadan configuree,
    la grille raccourcie est retournee a la place de la grille normale.
    ``department_id`` est optionnel : omis, la grille par defaut du CDC est
    retournee, comme avant qu'un departement puisse la parametrer.
    """
    from ..department_settings.services import GRID_NORMAL, GRID_RAMADAN, effective_slots

    is_ramadan = day is not None and ramadan_period(day, academic_year_id) is not None
    grid = GRID_RAMADAN if is_ramadan else GRID_NORMAL
    pairs = effective_slots(department_id, academic_year_id, grid=grid)
    return [
        {"index": index, "label": f"{start}-{end}", "start": start, "end": end}
        for index, (start, end) in enumerate(pairs, start=1)
    ]


def week_bounds(day: date) -> tuple[date, date]:
    """Semaine universitaire : dimanche -> jeudi (RG-01)."""
    offset = (day.weekday() - WEEK_START_WEEKDAY) % 7
    start = day - timedelta(days=offset)
    return start, start + timedelta(days=WEEK_DAY_COUNT - 1)


def is_weekend(day: date) -> bool:
    return day.weekday() in WEEKEND_WEEKDAYS


def entries(academic_year_id=None):
    queryset = AcademicCalendarEntry.objects.select_related("academic_year")
    if academic_year_id is not None:
        queryset = queryset.filter(academic_year_id=academic_year_id)
    return queryset.order_by("start_date", "pk")


def blocking_entry(day: date, academic_year_id=None):
    """Periode bloquante couvrant ``day`` (ou None)."""
    return (
        entries(academic_year_id)
        .filter(blocks_sessions=True, start_date__lte=day, end_date__gte=day)
        .first()
    )


def is_blocked(day: date, academic_year_id=None) -> bool:
    return is_weekend(day) or blocking_entry(day, academic_year_id) is not None


def blocked_reason(day: date, academic_year_id=None) -> str | None:
    if is_weekend(day):
        return "vendredi / samedi (hors semaine universitaire)"
    entry = blocking_entry(day, academic_year_id)
    return f"{entry.label} ({entry.get_kind_display()})" if entry else None


def validate_day(day: date, academic_year) -> None:
    """Refuse une seance un week-end ou pendant une periode bloquante."""
    reason = blocked_reason(day, getattr(academic_year, "pk", academic_year))
    if reason:
        raise ValidationError(
            {"date": [f"Aucune seance le {day:%d/%m/%Y} : {reason}."]}
        )


def split_series(days, academic_year) -> tuple[list, list]:
    """Separe les dates conservees des dates sautees (calendrier / week-end)."""
    year_id = getattr(academic_year, "pk", academic_year)
    kept, skipped = [], []
    for day in days:
        (skipped if is_blocked(day, year_id) else kept).append(day)
    return kept, skipped


def _ensure_calendar_admin(actor) -> None:
    if not has_role(actor, ADMIN_ROLES):
        raise PermissionDeniedError(
            "Seuls N1, N2 ou N3 peuvent modifier le calendrier academique."
        )


def _validate_payload(data: dict) -> dict:
    kind = data.get("kind") or CalendarKind.HOLIDAY
    if kind not in CalendarKind.values:
        raise ValidationError({"kind": ["Type de periode inconnu."]})
    start, end = data.get("start_date"), data.get("end_date")
    if not isinstance(start, date) or not isinstance(end, date):
        raise ValidationError({"start_date": ["Dates obligatoires (AAAA-MM-JJ)."]})
    if end < start:
        raise ValidationError({"end_date": ["La fin de periode precede son debut."]})
    label = str(data.get("label") or "").strip()
    if not label:
        raise ValidationError({"label": ["Le libelle est obligatoire."]})
    blocks = data.get("blocks_sessions")
    if blocks is None:
        blocks = kind in BLOCKING_CALENDAR_KINDS
    return {
        "academic_year": data["academic_year"],
        "kind": kind,
        "label": label[:120],
        "start_date": start,
        "end_date": end,
        "blocks_sessions": bool(blocks),
        "notes": str(data.get("notes") or "")[:255],
    }


def create_entry(*, actor, data: dict, request=None) -> AcademicCalendarEntry:
    _ensure_calendar_admin(actor)
    payload = _validate_payload(data)
    with transaction.atomic():
        entry = AcademicCalendarEntry.objects.create(**payload, created_by=actor)
        events.audit(
            "calendar_entry_created",
            actor=actor,
            target=entry,
            after={"kind": entry.kind, "start": entry.start_date.isoformat(), "end": entry.end_date.isoformat()},
            request=request,
        )
    return entry


def update_entry(*, actor, entry_id: int, data: dict, request=None) -> AcademicCalendarEntry:
    _ensure_calendar_admin(actor)
    with transaction.atomic():
        entry = AcademicCalendarEntry.objects.select_for_update().filter(pk=entry_id).first()
        if entry is None:
            raise NotFound("Periode du calendrier introuvable.")
        merged = {
            "academic_year": entry.academic_year,
            "kind": entry.kind,
            "label": entry.label,
            "start_date": entry.start_date,
            "end_date": entry.end_date,
            "blocks_sessions": entry.blocks_sessions,
            "notes": entry.notes,
            **{key: value for key, value in data.items() if value is not None},
        }
        payload = _validate_payload(merged)
        before = {"kind": entry.kind, "start": entry.start_date.isoformat(), "end": entry.end_date.isoformat()}
        for field, value in payload.items():
            setattr(entry, field, value)
        entry.save()
        events.audit(
            "calendar_entry_updated",
            actor=actor,
            target=entry,
            before=before,
            after={"kind": entry.kind, "start": entry.start_date.isoformat(), "end": entry.end_date.isoformat()},
            request=request,
        )
    return entry


def delete_entry(*, actor, entry_id: int, request=None) -> None:
    _ensure_calendar_admin(actor)
    with transaction.atomic():
        entry = AcademicCalendarEntry.objects.select_for_update().filter(pk=entry_id).first()
        if entry is None:
            raise NotFound("Periode du calendrier introuvable.")
        events.audit(
            "calendar_entry_deleted",
            actor=actor,
            target=entry,
            before={"kind": entry.kind, "label": entry.label},
            request=request,
        )
        entry.delete()


def overlaps_break(start: time, end: time, department_id=None, academic_year_id=None) -> bool:
    """Vrai si le creneau chevauche la pause dejeuner du departement (RG-02),
    ou celle du CDC (12:50-13:00) a defaut."""
    from ..department_settings.services import effective_break

    break_start_s, break_end_s = effective_break(department_id, academic_year_id)
    break_start = time.fromisoformat(break_start_s)
    break_end = time.fromisoformat(break_end_s)
    return start < break_end and end > break_start