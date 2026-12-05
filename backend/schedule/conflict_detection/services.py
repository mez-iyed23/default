"""Conflits d'emploi du temps, verifies cote serveur.

Deux seances se chevauchent si ``a.debut < b.fin`` et ``a.fin > b.debut`` le
meme jour : deux seances adjacentes (10:00 se termine quand l'autre commence)
ne sont donc pas en conflit. Seules les seances en brouillon ou publiees
occupent un creneau ; une seance annulee, refusee ou une demande de
rattrapage en attente ne bloque rien (la demande est re-verifiee a sa
validation).

Concurrence : sous PostgreSQL, ``lock_slots`` prend un verrou consultatif
transactionnel par ressource et par jour (enseignant, salle, groupe), dans un
ordre stable. Deux requetes concurrentes qui visent la meme ressource le meme
jour sont donc serialisees : la seconde relit les seances validees par la
premiere avant de decider. SQLite serialise deja toutes les ecritures.
"""
from __future__ import annotations

import re
from datetime import date as date_type
from datetime import time, timedelta
from typing import Iterable

from django.db import connection
from django.db.models import Q

from core.exceptions import ConflictError

from ..constants import (
    BLOCKING_STATUSES,
    MAX_GROUP_DAILY_SESSIONS,
    MAX_TEACHER_DAILY_SESSIONS,
)
from ..models import ExamSession, ScheduleSession


def _keys(*, day: date_type, teacher_id, room_id, program_id, level, academic_year_id) -> list[str]:
    stamp = day.isoformat()
    keys = []
    if teacher_id:
        keys.append(f"schedule:teacher:{teacher_id}:{stamp}")
    if room_id:
        keys.append(f"schedule:room:{room_id}:{stamp}")
    if program_id:
        keys.append(f"schedule:group:{program_id}:{level}:{academic_year_id}:{stamp}")
    return keys


def lock_slots(slots: Iterable[dict]) -> None:
    """Verrous consultatifs (PostgreSQL) sur les ressources visees, ordre stable."""
    if connection.vendor != "postgresql":
        return
    keys = sorted({key for slot in slots for key in _keys(**slot)})
    with connection.cursor() as cursor:
        for key in keys:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key])


def find_conflicts(
    *,
    day: date_type,
    start: time,
    end: time,
    teacher_id=None,
    room_id=None,
    program_id=None,
    level=None,
    academic_year_id=None,
    group_label: str = "",
    exclude_ids: Iterable[int] = (),
    include_exams: bool = True,
) -> list[dict]:
    """Retourne la liste des conflits (vide si le creneau est libre).

    Les EMD (CDC M1) occupent la salle et toute la section : elles bloquent
    donc un cours comme un autre examen (RG-06).
    """
    overlapping = ScheduleSession.objects.filter(
        date=day,
        start_time__lt=end,
        end_time__gt=start,
        status__in=BLOCKING_STATUSES,
    ).exclude(pk__in=[pk for pk in exclude_ids if pk])

    resource = Q(pk__in=[])
    if teacher_id:
        resource |= Q(teacher_id=teacher_id)
    if room_id:
        resource |= Q(room_id=room_id)
    if program_id:
        same_group = Q(program_id=program_id, level=level, academic_year_id=academic_year_id)
        if group_label:
            # Un sous-groupe entre en conflit avec la promotion entiere et avec
            # lui-meme, pas avec un autre sous-groupe.
            same_group &= Q(group_label="") | Q(group_label=group_label)
        resource |= same_group

    conflicts = []
    for other in overlapping.filter(resource).select_related(
        "teacher", "room", "module", "program"
    ).order_by("start_time", "pk"):
        kinds = []
        if teacher_id and other.teacher_id == teacher_id:
            kinds.append("teacher")
        if room_id and other.room_id == room_id:
            kinds.append("room")
        if (
            program_id
            and other.program_id == program_id
            and other.level == level
            and other.academic_year_id == academic_year_id
            and (not group_label or not other.group_label or other.group_label == group_label)
        ):
            kinds.append("group")
        conflicts.append(
            {
                "types": kinds,
                "session_id": other.pk,
                "date": other.date.isoformat(),
                "start_time": other.start_time.strftime("%H:%M"),
                "end_time": other.end_time.strftime("%H:%M"),
                "module": other.module.name,
                "teacher": other.teacher.nom_complet or other.teacher.matricule,
                "room": other.room.code,
                "group": _group_label(other),
                "status": other.status,
            }
        )
    if include_exams:
        exams = ExamSession.objects.filter(
            date=day, start_time__lt=end, end_time__gt=start, status__in=BLOCKING_STATUSES
        ).select_related("room", "module", "program")
        exam_resource = Q(pk__in=[])
        if room_id:
            exam_resource |= Q(room_id=room_id)
        if program_id:
            exam_resource |= Q(program_id=program_id, level=level, academic_year_id=academic_year_id)
        for other in exams.filter(exam_resource).order_by("start_time", "pk"):
            kinds = []
            if room_id and other.room_id == room_id:
                kinds.append("room")
            if (
                program_id
                and other.program_id == program_id
                and other.level == level
                and other.academic_year_id == academic_year_id
            ):
                kinds.append("group")
            conflicts.append(
                {
                    "types": kinds,
                    "source": "exam",
                    "session_id": other.pk,
                    "date": other.date.isoformat(),
                    "start_time": other.start_time.strftime("%H:%M"),
                    "end_time": other.end_time.strftime("%H:%M"),
                    "module": other.module.name,
                    "teacher": "",
                    "room": other.room.code,
                    "group": _group_label(other),
                    "status": other.status,
                }
            )
    return conflicts


def _group_label(session) -> str:
    label = f"{session.program.code} N{session.level}"
    group_label = getattr(session, "group_label", "")
    return f"{label} {group_label}" if group_label else label


_TYPE_LABELS = {"teacher": "enseignant", "room": "salle", "group": "groupe"}


def describe(conflict: dict) -> str:
    kinds = ", ".join(_TYPE_LABELS[kind] for kind in conflict["types"])
    return (
        f"Conflit ({kinds}) avec « {conflict['module']} » le {conflict['date']} "
        f"de {conflict['start_time']} a {conflict['end_time']} "
        f"(salle {conflict['room']}, {conflict['teacher']}, {conflict['group']})."
    )


def raise_if_conflicts(conflicts: list[dict]) -> None:
    """409 explicite : le premier conflit dans le message, tous dans ``details``."""
    if conflicts:
        message = describe(conflicts[0])
        if len(conflicts) > 1:
            message += f" ({len(conflicts) - 1} autre(s) conflit(s).)"
        raise ConflictError(message, details={"conflicts": conflicts})


# --------------------------------------------------------------------------- avertissements
_FRENCH_WEEKDAYS = {
    0: "Lundi", 1: "Mardi", 2: "Mercredi", 3: "Jeudi", 4: "Vendredi", 5: "Samedi", 6: "Dimanche",
}
_TIME_RANGE_RE = re.compile(r"(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})")


def _slot_matches(slot, day: date_type, start: time, end: time) -> bool:
    """Un libelle M0 (« Lundi 08:00-09:30 » ou date ISO) couvre-t-il le creneau ?"""
    if not isinstance(slot, str):
        return False
    match = _TIME_RANGE_RE.search(slot)
    if not match:
        return False
    try:
        slot_start = time(int(match.group(1)), int(match.group(2)))
        slot_end = time(int(match.group(3)), int(match.group(4)))
    except ValueError:
        return False
    if not (slot_start < end and slot_end > start):
        return False
    text = slot.strip().lower()
    if _FRENCH_WEEKDAYS[day.weekday()].lower() in text:
        return True
    return day.isoformat() in text


def _teacher_unavailable(teacher_id, day, start, end, academic_year_id) -> list[str]:
    from charges.models import TeacherWish

    sheets = TeacherWish.objects.filter(teacher_id=teacher_id)
    if academic_year_id:
        sheets = sheets.filter(campaign__academic_year_id=academic_year_id)
    matched: list[str] = []
    for slots in sheets.values_list("unavailable_slots", flat=True):
        for slot in slots or []:
            if slot not in matched and _slot_matches(slot, day, start, end):
                matched.append(slot)
    return matched


def _debt_overlap(module_id, academic_year_id, day, start, end, exclude_ids) -> list[str]:
    from academic_structure.models import DebtEnrollment

    excluded = [pk for pk in exclude_ids if pk]
    names: list[str] = []
    debts = DebtEnrollment.objects.filter(
        module_id=module_id, academic_year_id=academic_year_id
    ).select_related("student")
    for debt in debts:
        clash = ScheduleSession.objects.filter(
            date=day,
            start_time__lt=end,
            end_time__gt=start,
            status__in=BLOCKING_STATUSES,
            program_id=debt.original_program_id,
            level=debt.original_level,
            academic_year_id=academic_year_id,
        ).exclude(pk__in=excluded).exists()
        if clash:
            names.append(debt.student.matricule)
    return names


def _daily_load(*, day, exclude_ids, **resource) -> int:
    """Nombre de seances occupant deja la ressource ce jour-la (toute la journee)."""
    return len(
        find_conflicts(day=day, start=time.min, end=time.max, exclude_ids=exclude_ids, include_exams=False, **resource)
    )


def find_warnings(
    *,
    day: date_type,
    start: time,
    end: time,
    teacher_id=None,
    program_id=None,
    level=None,
    academic_year_id=None,
    group_label: str = "",
    session_type: str = "",
    module_id=None,
    exclude_ids: Iterable[int] = (),
) -> list[dict]:
    """RG-08 : signalements non bloquants.

    Couvre la charge quotidienne, le CM en sous-groupe, l'indisponibilite
    declaree par l'enseignant (voeux M0) et les chevauchements d'etudiants
    debiteurs avec leur cohorte d'origine (RG-21).
    """
    from academic_structure.models import Program

    from ..calendar.services import slot_grid

    exclude_ids = [pk for pk in exclude_ids if pk]
    warnings = []
    department_id = (
        Program.objects.filter(pk=program_id).values_list("department_id", flat=True).first()
        if program_id
        else None
    )
    official = slot_grid(day, academic_year_id, department_id)
    grid = {(time.fromisoformat(slot["start"]), time.fromisoformat(slot["end"])) for slot in official}
    if (start, end) not in grid:
        warnings.append(
            {
                "code": "OFF_GRID",
                "message": (
                    f"Le creneau {start:%H:%M}-{end:%H:%M} ne correspond a aucun creneau officiel "
                    "(CDC M1) : une exception doit etre justifiee."
                ),
                "details": {"start_time": start.strftime("%H:%M"), "end_time": end.strftime("%H:%M")},
            }
        )
    if teacher_id:
        count = _daily_load(day=day, exclude_ids=exclude_ids, teacher_id=teacher_id)
        if count + 1 > MAX_TEACHER_DAILY_SESSIONS:
            warnings.append(
                {
                    "code": "TEACHER_DAILY_LOAD",
                    "message": (
                        f"L'enseignant aurait {count + 1} seances ce jour-la "
                        f"(au-dela de {MAX_TEACHER_DAILY_SESSIONS})."
                    ),
                    "details": {"teacher_id": teacher_id, "sessions": count + 1},
                }
            )
    if program_id:
        count = _daily_load(
            day=day,
            exclude_ids=exclude_ids,
            program_id=program_id,
            level=level,
            academic_year_id=academic_year_id,
            group_label=group_label,
        )
        if count + 1 > MAX_GROUP_DAILY_SESSIONS:
            warnings.append(
                {
                    "code": "GROUP_DAILY_LOAD",
                    "message": (
                        f"Le groupe aurait {count + 1} seances ce jour-la "
                        f"(au-dela de {MAX_GROUP_DAILY_SESSIONS})."
                    ),
                    "details": {"program_id": program_id, "level": level, "sessions": count + 1},
                }
            )
    if teacher_id:
        unavailable = _teacher_unavailable(teacher_id, day, start, end, academic_year_id)
        if unavailable:
            warnings.append(
                {
                    "code": "TEACHER_UNAVAILABLE",
                    "message": (
                        f"L'enseignant a declare ce creneau indisponible dans ses voeux : "
                        f"{', '.join(unavailable)}."
                    ),
                    "details": {"teacher_id": teacher_id, "slots": unavailable},
                }
            )
    if module_id and academic_year_id:
        debt = _debt_overlap(module_id, academic_year_id, day, start, end, exclude_ids)
        if debt:
            warnings.append(
                {
                    "code": "DEBT_OVERLAP",
                    "message": (
                        f"{len(debt)} etudiant(s) en dette sur ce module ont un cours en meme temps "
                        f"dans leur groupe d'origine : {', '.join(debt)}."
                    ),
                    "details": {"students": debt},
                }
            )
    if session_type == "CM" and group_label:
        warnings.append(
            {
                "code": "CM_SUBGROUP",
                "message": "Un CM s'adresse normalement a la promotion entiere (RG-06) : sous-groupe ignore pour la promotion.",
                "details": {"group_label": group_label},
            }
        )
    return warnings


# --------------------------------------------------------------------------- resolutions
def suggest_resolutions(
    *,
    day: date_type,
    start: time,
    end: time,
    teacher_id=None,
    room_id=None,
    program_id=None,
    level=None,
    academic_year_id=None,
    group_label: str = "",
    session_type: str = "",
    program=None,
    headcount=None,
    exclude_ids: Iterable[int] = (),
    limit: int = 6,
) -> list[dict]:
    """CDC M1 : au moins 3 solutions valides, chacune justifiee.

    Chaque proposition est **re-verifiee** (conflits, maintenance, type et
    capacite de salle, calendrier) avant d'etre renvoyee : aucune suggestion
    n'est devinee. Trois familles : autre creneau le meme jour, autre salle au
    meme creneau, meme creneau un autre jour ouvrable de la semaine.
    """
    from academic_structure.models import Program

    from ..calendar.services import is_blocked, slot_grid, week_bounds
    from ..constants import ALLOWED_ROOM_KINDS
    from ..models import Room

    department_id = (
        Program.objects.filter(pk=program_id).values_list("department_id", flat=True).first()
        if program_id
        else None
    )
    official_slots = [(slot["start"], slot["end"]) for slot in slot_grid(day, academic_year_id, department_id)]
    exclude_ids = [pk for pk in exclude_ids if pk]
    resource = {
        "teacher_id": teacher_id,
        "program_id": program_id,
        "level": level,
        "academic_year_id": academic_year_id,
        "group_label": group_label,
        "exclude_ids": exclude_ids,
    }
    suggestions: list[dict] = []

    def free(**kwargs) -> bool:
        return not find_conflicts(**{**resource, **kwargs})

    # 1. Autres creneaux de la grille officielle, le meme jour, dans la meme salle.
    for slot_start, slot_end in official_slots:
        s, e = time.fromisoformat(slot_start), time.fromisoformat(slot_end)
        if (s, e) == (start, end) or not free(day=day, start=s, end=e, room_id=room_id):
            continue
        suggestions.append(
            {
                "kind": "slot",
                "date": day.isoformat(),
                "start_time": slot_start,
                "end_time": slot_end,
                "room_id": room_id,
                "reason": (
                    f"Creneau officiel {slot_start}-{slot_end} le {day.isoformat()} : "
                    "enseignant, salle et groupe libres, meme salle conservee."
                ),
            }
        )

    # 2. Autres salles compatibles, au meme creneau.
    if room_id and program is not None:
        allowed = ALLOWED_ROOM_KINDS.get(session_type)
        candidates = Room.objects.filter(is_active=True).exclude(pk=room_id).select_related("department")
        if allowed:
            candidates = candidates.filter(kind__in=allowed)
        if headcount is not None:
            candidates = candidates.filter(capacity__gte=headcount)
        for room in candidates.order_by("code"):
            if not room.allows_department(program.department_id) or room.under_maintenance(day):
                continue
            if not free(day=day, start=start, end=end, room_id=room.pk):
                continue
            suggestions.append(
                {
                    "kind": "room",
                    "date": day.isoformat(),
                    "start_time": start.strftime("%H:%M"),
                    "end_time": end.strftime("%H:%M"),
                    "room_id": room.pk,
                    "room_code": room.code,
                    "reason": (
                        f"Salle {room.code} ({room.get_kind_display()}, {room.capacity} places) libre sur "
                        f"{start:%H:%M}-{end:%H:%M}, type et capacite compatibles, hors maintenance."
                    ),
                }
            )

    # 3. Meme creneau, un autre jour ouvrable de la semaine universitaire.
    week_start, week_end = week_bounds(day)
    other = week_start
    while other <= week_end and len(suggestions) < limit:
        if other != day and not is_blocked(other, academic_year_id):
            if free(day=other, start=start, end=end, room_id=room_id):
                suggestions.append(
                    {
                        "kind": "day",
                        "date": other.isoformat(),
                        "start_time": start.strftime("%H:%M"),
                        "end_time": end.strftime("%H:%M"),
                        "room_id": room_id,
                        "reason": (
                            f"Meme creneau le {other.isoformat()} : jour ouvrable de la semaine "
                            "(dimanche-jeudi), hors calendrier bloquant, toutes ressources libres."
                        ),
                    }
                )
        other += timedelta(days=1)

    return suggestions[:limit]


# --------------------------------------------------------------------------- rapport
def _shared_kinds(a: ScheduleSession, b: ScheduleSession) -> list[str]:
    kinds = []
    if a.teacher_id == b.teacher_id:
        kinds.append("teacher")
    if a.room_id == b.room_id:
        kinds.append("room")
    if (
        a.program_id == b.program_id
        and a.level == b.level
        and a.academic_year_id == b.academic_year_id
        and (not a.group_label or not b.group_label or a.group_label == b.group_label)
    ):
        kinds.append("group")
    return kinds


def _brief(session: ScheduleSession) -> dict:
    return {
        "session_id": session.pk,
        "start_time": session.start_time.strftime("%H:%M"),
        "end_time": session.end_time.strftime("%H:%M"),
        "module": session.module.name,
        "teacher": session.teacher.nom_complet or session.teacher.matricule,
        "room": session.room.code,
        "group": _group_label(session),
        "status": session.status,
        "session_type": session.session_type,
    }


def conflict_report(queryset, *, date_from=None, date_to=None) -> dict:
    """CDC M1 : rapport des conflits entre seances deja enregistrees.

    Compare les seances deux a deux par jour (chevauchement + ressource
    commune). Limite a 1000 seances pour rester utilisable en ligne.
    """
    sessions = list(
        queryset.select_related("teacher", "room", "module", "program").order_by("date", "start_time", "pk")[:1000]
    )
    by_day: dict = {}
    for session in sessions:
        by_day.setdefault(session.date, []).append(session)
    rows = []
    for day, items in sorted(by_day.items()):
        for index, first in enumerate(items):
            for second in items[index + 1 :]:
                if second.start_time >= first.end_time:
                    break  # trie par heure de debut : plus aucun chevauchement possible
                kinds = _shared_kinds(first, second)
                if kinds:
                    rows.append(
                        {
                            "date": day.isoformat(),
                            "types": kinds,
                            "sessions": [_brief(first), _brief(second)],
                        }
                    )
    return {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "session_count": len(sessions),
        "conflict_count": len(rows),
        "conflicts": rows,
    }
