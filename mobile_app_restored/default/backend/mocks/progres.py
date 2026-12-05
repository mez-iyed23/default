"""PROGRES simulé : référentiel étudiant en lecture seule.

Les données sont **fictives**. Elles servent à démontrer et tester le
provisionnement des étudiants (idempotence, identifiant stable ``progres_id``).
"""

from __future__ import annotations

from .errors import MockOperationNotFound, MockRecordNotFound

__all__ = ["HANDLERS", "STUDENTS", "dispatch"]

SERVICE_NAME = "progres-mock"

#: Jeu de données déterministe. ``progres_id`` est la clé stable : on ne
#: reconnaît jamais un étudiant par son nom.
STUDENTS: tuple[dict, ...] = (
    {
        "progres_id": "PGR-1001",
        "matricule": "20250001",
        "first_name": "Amine",
        "last_name": "Ben Salah",
        "email": "amine.bensalah@example.edu",
        "program_code": "GL",
        "level": 1,
    },
    {
        "progres_id": "PGR-1002",
        "matricule": "20250002",
        "first_name": "Sarra",
        "last_name": "Trabelsi",
        "email": "sarra.trabelsi@example.edu",
        "program_code": "GL",
        "level": 1,
    },
    {
        "progres_id": "PGR-1003",
        "matricule": "20250003",
        "first_name": "Youssef",
        "last_name": "Gharbi",
        "email": "youssef.gharbi@example.edu",
        "program_code": "GL",
        "level": 2,
    },
    {
        "progres_id": "PGR-2001",
        "matricule": "20241011",
        "first_name": "Ines",
        "last_name": "Mansouri",
        "email": "ines.mansouri@example.edu",
        "program_code": "INFO",
        "level": 2,
    },
    {
        "progres_id": "PGR-2002",
        "matricule": "20241012",
        "first_name": "Mehdi",
        "last_name": "Khelifi",
        "email": "mehdi.khelifi@example.edu",
        "program_code": "INFO",
        "level": 3,
    },
    {
        "progres_id": "PGR-3001",
        "matricule": "20239001",
        "first_name": "Rania",
        "last_name": "Ayari",
        "email": "rania.ayari@example.edu",
        "program_code": "GL",
        "level": 3,
    },
)

MAX_PAGE_SIZE = 200


def health(payload: dict, method: str = "GET") -> dict:
    """Sonde de disponibilité du service simulé."""
    return {"status": "ok", "service": SERVICE_NAME, "students": len(STUDENTS)}


def list_students(payload: dict, method: str = "GET") -> dict:
    """Retourne une page d'étudiants, filtrable par parcours."""
    try:
        page = int(payload.get("page") or 1)
        page_size = int(payload.get("page_size") or 50)
    except (TypeError, ValueError) as exc:
        raise ValueError("« page » et « page_size » doivent être entiers.") from exc

    page = max(1, page)
    page_size = min(max(1, page_size), MAX_PAGE_SIZE)
    program_code = (payload.get("program_code") or "").strip().upper()

    rows = [
        student
        for student in STUDENTS
        if not program_code or student["program_code"] == program_code
    ]
    start = (page - 1) * page_size
    window = rows[start : start + page_size]
    return {
        "items": [dict(student) for student in window],
        "page": page,
        "page_size": page_size,
        "total": len(rows),
        "has_next": start + page_size < len(rows),
    }


def get_student(payload: dict, method: str = "GET") -> dict:
    """Retourne une fiche étudiant par son identifiant PROGRES."""
    progres_id = str(payload.get("progres_id") or "").strip()
    if not progres_id:
        raise ValueError("Le paramètre « progres_id » est obligatoire.")
    for student in STUDENTS:
        if student["progres_id"] == progres_id:
            return dict(student)
    raise MockRecordNotFound(f"Aucun étudiant PROGRES avec l'identifiant {progres_id}.")


HANDLERS = {
    "health": health,
    "students.get": get_student,
    "students.list": list_students,
}


def dispatch(operation: str, payload: dict, method: str = "POST") -> dict:
    """Route une opération vers son gestionnaire."""
    handler = HANDLERS.get(operation)
    if handler is None:
        raise MockOperationNotFound(f"Opération PROGRES inconnue : {operation}.")
    return handler(payload, method=method)
