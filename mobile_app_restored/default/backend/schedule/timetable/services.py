"""Requetes d'emploi du temps : filtres communs, semaine, semestre."""
from __future__ import annotations

from datetime import date

from django.apps import apps
from django.db.models import BooleanField, Exists, OuterRef, QuerySet, Subquery, Value

from rest_framework.exceptions import ValidationError

from ..constants import SessionStatus
from ..models import ScheduleSession
from ..permissions import visible_sessions

MAX_DB_INT = 2_147_483_647
INT_FILTERS = {
    "semester": "semester_id",
    "program": "program_id",
    "academic_year": "academic_year_id",
    "module": "module_id",
    "teacher": "teacher_id",
    "room": "room_id",
    "level": "level",
}


def parse_int(params, name: str):
    raw = params.get(name)
    if raw in (None, ""):
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValidationError({name: ["Doit etre un entier."]}) from None
    if value < 0 or value > MAX_DB_INT:
        raise ValidationError({name: ["Valeur hors limites."]})
    return value


def parse_date(params, name: str, *, required: bool = False):
    raw = params.get(name)
    if raw in (None, ""):
        if required:
            raise ValidationError({name: ["Ce parametre est obligatoire (AAAA-MM-JJ)."]})
        return None
    try:
        return date.fromisoformat(str(raw))
    except ValueError:
        raise ValidationError({name: ["Date invalide (format AAAA-MM-JJ)."]}) from None


ACTIVE_MAKEUP_STATUSES = (SessionStatus.DRAFT, SessionStatus.PUBLISHED, SessionStatus.REQUESTED)


def _attendance_sheet_flag():
    """Vrai si P3 a ouvert une feuille de presence liee a la seance (lecture seule)."""
    if not apps.is_installed("attendance"):
        return Value(False, output_field=BooleanField())
    sheets = apps.get_model("attendance", "AttendanceSession").objects.filter(timetable_session_id=OuterRef("pk"))
    return Exists(sheets)


def base_queryset() -> QuerySet:
    active_makeup = ScheduleSession.objects.filter(
        original_session=OuterRef("pk"), status__in=ACTIVE_MAKEUP_STATUSES
    ).values("pk")[:1]
    return ScheduleSession.objects.select_related(
        "module__teaching_unit__program", "program", "semester", "academic_year", "teacher", "room",
        "original_session",
    ).annotate(active_makeup_id=Subquery(active_makeup), has_attendance_sheet=_attendance_sheet_flag())


def filtered(params, user) -> QuerySet:
    """Seances visibles par l'utilisateur, filtrees et triees chronologiquement."""
    queryset = visible_sessions(base_queryset(), user)
    for name, field in INT_FILTERS.items():
        value = parse_int(params, name)
        if value is not None:
            queryset = queryset.filter(**{field: value})
    if params.get("mine") in ("1", "true"):
        queryset = queryset.filter(teacher=user)
    group_label = params.get("group_label")
    if group_label:
        # Les seances de la promotion entiere concernent aussi chaque sous-groupe.
        queryset = queryset.filter(group_label__in=["", group_label])
    status = params.get("status")
    if status:
        if status not in SessionStatus.values:
            raise ValidationError({"status": ["Statut inconnu."]})
        queryset = queryset.filter(status=status)
    elif params.get("include_rejected") not in ("1", "true"):
        queryset = queryset.exclude(status__in=(SessionStatus.REJECTED,))
    if params.get("is_makeup") in ("1", "true"):
        queryset = queryset.filter(is_makeup=True)
    date_from = parse_date(params, "date_from")
    date_to = parse_date(params, "date_to")
    if date_from and date_to and date_to < date_from:
        raise ValidationError({"date_to": ["La fin de periode precede son debut."]})
    if date_from:
        queryset = queryset.filter(date__gte=date_from)
    if date_to:
        queryset = queryset.filter(date__lte=date_to)
    return queryset.order_by("date", "start_time", "pk")


def week_bounds(day: date) -> tuple[date, date]:
    """Semaine universitaire dimanche-jeudi (CDC M1 / RG-01)."""
    from ..calendar.services import week_bounds as university_week_bounds

    return university_week_bounds(day)
