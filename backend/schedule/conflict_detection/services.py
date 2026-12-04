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

from datetime import date as date_type
from datetime import time
from typing import Iterable

from django.db import connection
from django.db.models import Q

from core.exceptions import ConflictError

from ..constants import BLOCKING_STATUSES
from ..models import ScheduleSession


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
) -> list[dict]:
    """Retourne la liste des conflits (vide si le creneau est libre)."""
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
    return conflicts


def _group_label(session: ScheduleSession) -> str:
    label = f"{session.program.code} N{session.level}"
    return f"{label} {session.group_label}" if session.group_label else label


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
