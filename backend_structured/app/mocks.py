"""R13 room availability and PROGRES student snapshots (idempotent mocks).

No network calls: the responses are deterministic so tests and demos can rely
on them. R13 is consulted by timetable writes before a room is booked.
"""

from __future__ import annotations

PROGRES_SOURCE = "progres-mock"
R13_SOURCE = "r13-mock"

PROGRES_STUDENTS = (
    {"progres_id": "PGR-1001", "matricule": "20250001", "program_code": "INFO-L1", "group": "G1"},
    {"progres_id": "PGR-1002", "matricule": "20250002", "program_code": "INFO-L1", "group": "G1"},
    {"progres_id": "PGR-2001", "matricule": "20240001", "program_code": "MATH-L1", "group": "G1"},
)

# Deterministic external occupancy.
_R13_RULES = (
    # (room prefix, weekday, start >=, end <=)
    ("LABO", 4, "13:00", "18:00"),
    ("AMPHI-A", 0, "00:00", "09:00"),
)


def progres_fetch(matricule: str | None = None) -> list[dict]:
    if matricule:
        return [s for s in PROGRES_STUDENTS if s["matricule"] == matricule]
    return list(PROGRES_STUDENTS)


def r13_room_availability(
    room_code: str, day: int, start_time: str, end_time: str
) -> dict:
    """Return R13's view of a room for a weekday/time window."""
    code = (room_code or "").upper()
    available = True
    reason = "Aucun conflit signalé par R13."
    for prefix, blocked_day, window_start, window_end in _R13_RULES:
        if (
            code.startswith(prefix)
            and day == blocked_day
            and start_time >= window_start
            and end_time <= window_end
        ):
            available = False
            reason = f"Salle {code} indisponible selon R13 sur ce créneau."
            break
    return {
        "source": R13_SOURCE,
        "room": code,
        "day": day,
        "start_time": start_time,
        "end_time": end_time,
        "available": available,
        "reason": reason,
    }
