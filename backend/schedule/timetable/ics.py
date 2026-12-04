"""Export iCalendar (RFC 5545) des seances visibles.

Permet aux enseignants et etudiants d'abonner leur agenda (Google, Outlook,
telephone) a leur emploi du temps. Seules les seances publiees, ou annulees
apres publication (exportees en ``STATUS:CANCELLED``), sont exportees : un
brouillon n'est jamais diffuse, meme pour un administrateur.
"""
from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from typing import Iterable

from django.utils import timezone

from ..constants import SessionStatus
from ..models import ScheduleSession

PRODID = "-//R2 Pedagogie//Emploi du temps M1//FR"
UID_DOMAIN = "r2-pedagogie.schedule"


def _escape(value: str) -> str:
    return (
        str(value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    """Repli des lignes a 75 octets (RFC 5545, 3.1)."""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    parts, current = [], b""
    for char in line:
        piece = char.encode("utf-8")
        limit = 75 if not parts else 74
        if len(current) + len(piece) > limit:
            parts.append(current.decode("utf-8"))
            current = b""
        current += piece
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def _local(day, moment) -> str:
    """Heure « flottante » (RFC 5545, 3.3.5) : les horaires de l'emploi du temps
    sont des heures murales de l'etablissement ; l'agenda les affiche telles
    quelles, independamment du TIME_ZONE serveur (UTC dans le socle P1)."""
    return datetime.combine(day, moment).strftime("%Y%m%dT%H%M%S")


def _group(session: ScheduleSession) -> str:
    label = f"{session.program.code} N{session.level}"
    return f"{label} {session.group_label}" if session.group_label else label


def build_calendar(sessions: Iterable[ScheduleSession], *, name: str = "Emploi du temps") -> str:
    stamp = timezone.now().astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape(name)}",
    ]
    for session in sessions:
        cancelled = session.status == SessionStatus.CANCELLED
        summary = f"{'Rattrapage - ' if session.is_makeup else ''}{session.module.name} ({session.session_type})"
        teacher = session.teacher.get_full_name() if session.teacher else ""
        description = [f"Groupe : {_group(session)}", f"Enseignant : {teacher or session.teacher}"]
        if cancelled and session.cancellation_reason:
            description.append(f"Annulee : {session.cancellation_reason}")
        if session.notes:
            description.append(session.notes)
        location = f"{session.room.code} - {session.room.name}" if session.room else ""
        lines += [
            "BEGIN:VEVENT",
            f"UID:session-{session.pk}@{UID_DOMAIN}",
            f"DTSTAMP:{stamp}",
            f"SEQUENCE:{session.revision or 0}",
            f"DTSTART:{_local(session.date, session.start_time)}",
            f"DTEND:{_local(session.date, session.end_time)}",
            f"SUMMARY:{_escape(('ANNULE - ' if cancelled else '') + summary)}",
            f"LOCATION:{_escape(location)}",
            f"DESCRIPTION:{_escape(chr(10).join(description))}",
            f"STATUS:{'CANCELLED' if cancelled else 'CONFIRMED'}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"
