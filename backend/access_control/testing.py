"""Fixtures partagees par les tests M1 / M3.

Les tests ne doivent plus creer de « module » propre au depot de ressources :
ils utilisent la structure academique P1, ici construite de facon idempotente.
"""

from __future__ import annotations

from datetime import date

from django.contrib.auth import get_user_model

from academic_structure.models import (
    AcademicYear,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    TeachingUnit,
)
from authorization.services import assign_role, ensure_default_roles

User = get_user_model()

MOT_DE_PASSE = "motdepasse"


def creer_utilisateur(matricule: str, role: str | None = None, **extra):
    """Cree un compte P1 (matricule + mot de passe) et lui attribue un role."""
    extra.setdefault("first_name", matricule.title())
    extra.setdefault("last_name", "Demo")
    utilisateur = User.objects.create_user(matricule, password=MOT_DE_PASSE, **extra)
    if role:
        attribuer_role(utilisateur, role)
    return utilisateur


def attribuer_role(utilisateur, code: str):
    """Attribue un role P1 (A1, A2, A3, N1, N2, N3)."""
    ensure_default_roles()
    grant, _ = assign_role(utilisateur, code)
    return grant


def creer_module(code: str = "GL301", nom: str = "Architecture logicielle") -> Module:
    """Cree (ou retourne) un module rattache a la structure academique P1."""
    annee, _ = AcademicYear.objects.get_or_create(
        label="2025-2026",
        defaults={
            "start_date": date(2025, 9, 1),
            "end_date": date(2026, 8, 31),
            "is_current": True,
        },
    )
    faculte, _ = Faculty.objects.get_or_create(
        code="FST", defaults={"name": "Faculte des sciences et technologies"}
    )
    departement, _ = Department.objects.get_or_create(
        faculty=faculte, code="GL", defaults={"name": "Genie logiciel"}
    )
    programme, _ = Program.objects.get_or_create(
        department=departement, code="GL", defaults={"name": "Licence Genie logiciel"}
    )
    semestre, _ = Semester.objects.get_or_create(
        program=programme,
        academic_year=annee,
        number=1,
        defaults={"label": "Semestre 1"},
    )
    ue, _ = TeachingUnit.objects.get_or_create(
        program=programme, semester=semestre, code="GL3", defaults={"name": "Unite GL3"}
    )
    module, _ = Module.objects.get_or_create(
        teaching_unit=ue, code=code, defaults={"name": nom}
    )
    return module
