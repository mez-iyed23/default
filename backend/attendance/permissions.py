"""Roles P1 et permissions DRF du module presences.

Toutes les decisions d'acces passent par ``authorization.services`` du socle
P1 : aucun modele de role, aucune lecture directe de ``UserRole``.
"""
from __future__ import annotations

from typing import Any, Iterable

from academic_structure.models import Program, TeachingAssignment
from authorization.services import active_grants, has_any_role, role_codes_for
from rest_framework.permissions import BasePermission

from .constants import Role

#: Roles autorises a piloter les donnees de presence d'un module.
STAFF_ROLES = (Role.N1, Role.N2, Role.N3)
#: Roles autorises a instruire un justificatif ou une alerte de rapport (departement N1 uniquement).
REVIEW_ROLES = (Role.N1,)
#: Roles autorises a decider d'une exclusion (faculte).
FACULTY_ROLES = (Role.N2, Role.N3)
#: Roles autorises a consulter les rapports de presence (A1 et A3 strictement exclus).
REPORT_ROLES = (Role.TEACHER, Role.N1, Role.N2, Role.N3)


def role_codes(user: Any) -> set[str]:
    """Codes des roles actifs (ensemble vide si non authentifie)."""
    return role_codes_for(user)


def get_role(user: Any) -> str | None:
    """Role le plus eleve de l'utilisateur (ou ADMIN pour un superutilisateur)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    if getattr(user, "is_superuser", False):
        return Role.ADMIN
    codes = role_codes(user)
    for code in (Role.N3, Role.N2, Role.N1, Role.ATS, Role.TEACHER, Role.STUDENT):
        if code in codes:
            return code
    return None


def has_role(user: Any, *codes: str) -> bool:
    """Vrai si l'utilisateur detient un des roles (toutes portees confondues)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if not getattr(user, "is_active", True):
        return False
    if getattr(user, "is_superuser", False):
        return True
    codes = tuple(codes)
    if not codes:
        return False
    return has_any_role(user, codes)


def has_scoped_role(user: Any, codes: Iterable[str], program) -> bool:
    """Vrai si le role est detenu **dans la portee** du parcours demande.

    Une attribution globale couvre tout ; une attribution departement/faculte
    ne couvre que ses parcours.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    if program is None:
        return has_role(user, *codes)
    department = program.department
    return has_any_role(
        user,
        tuple(codes),
        department=department,
        faculty=getattr(department, "faculty", None),
        program=program,
    )


def scope_program_ids(user: Any) -> set[int] | None:
    """Parcours dont l'utilisateur peut lire les donnees de presence.

    ``None`` = portee globale (N3 / superutilisateur), conformement au socle P1.
    Un ensemble vide = aucun parcours couvert : l'appelant ne doit rien montrer.

    Les attributions N1/N2 sont resolues par portee reelle : un droit sur un
    parcours couvre ce parcours, un droit sur un departement couvre ses
    parcours, un droit sur une faculte couvre les parcours de ses departements.
    Une attribution sans portee est globale (meme semantique que
    ``authorization.services._scope_query``).
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    if getattr(user, "is_superuser", False) or has_role(user, Role.N3):
        return None
    if not has_role(user, Role.N1, Role.N2):
        return set()

    program_ids: set[int] = set()
    grants = active_grants(user).filter(role__code__in=(Role.N1, Role.N2))
    for grant in grants:
        if grant.program_id:
            program_ids.add(grant.program_id)
        elif grant.department_id:
            program_ids.update(
                Program.objects.filter(department_id=grant.department_id).values_list(
                    "id", flat=True
                )
            )
        elif grant.faculty_id:
            program_ids.update(
                Program.objects.filter(department__faculty_id=grant.faculty_id).values_list(
                    "id", flat=True
                )
            )
        else:
            return None
    return program_ids


def scope_module_ids(user: Any) -> set[int] | None:
    """Modules suivis par un enseignant via les affectations P1.

    ``None`` = portee globale (N3 / superutilisateur). Un ensemble vide = aucune
    affectation : l'enseignant ne doit rien voir hors de ses seances.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    if getattr(user, "is_superuser", False) or has_role(user, Role.N3):
        return None
    return set(
        TeachingAssignment.objects.filter(teacher=user).values_list("module_id", flat=True)
    )


def teacher_allowed_scope(user: Any) -> tuple[set[int], set[int]]:
    """Retourne (module_ids, program_ids) accessibles a un enseignant (A2)."""
    from academic_structure.models import Module
    from .models import AttendanceSession

    assigned_modules = set(
        TeachingAssignment.objects.filter(teacher=user).values_list("module_id", flat=True)
    )
    session_qs = AttendanceSession.objects.filter(teacher=user)
    session_modules = set(session_qs.values_list("module_id", flat=True))
    module_ids = assigned_modules | session_modules

    program_ids = set(
        Module.objects.filter(pk__in=module_ids).values_list("teaching_unit__program_id", flat=True)
    ) | set(session_qs.values_list("program_id", flat=True))
    return module_ids, program_ids


def can_read_reports(user: Any) -> bool:
    """Vrai si l'utilisateur peut consulter les rapports de presence (A2/N1/N2/N3)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return has_role(user, *REPORT_ROLES)


def is_teacher(user: Any) -> bool:
    return has_role(user, Role.TEACHER)


def is_student(user: Any) -> bool:
    return has_role(user, Role.STUDENT)


def is_department(user: Any) -> bool:
    return has_role(user, Role.N1)


def is_faculty(user: Any) -> bool:
    return has_role(user, Role.N2)


def is_staff_authority(user: Any) -> bool:
    """N1 / N2 / N3 : lecture etendue des donnees de presence."""
    return has_role(user, *STAFF_ROLES)


class RoleRequired(BasePermission):
    """Permission parametree par ``required_roles``."""

    required_roles: tuple[str, ...] = ()
    message = "Votre role ne permet pas cette action."

    def has_permission(self, request, view) -> bool:  # noqa: D102
        required = getattr(view, "required_roles", None) or self.required_roles
        return has_role(request.user, *required)


class IsTeacher(RoleRequired):
    required_roles = (Role.TEACHER,)


class IsStudent(RoleRequired):
    required_roles = (Role.STUDENT,)


class IsDepartment(RoleRequired):
    required_roles = REVIEW_ROLES


class IsFaculty(RoleRequired):
    required_roles = FACULTY_ROLES


class IsStaffRole(RoleRequired):
    required_roles = (Role.TEACHER, *STAFF_ROLES)


class IsReportReader(RoleRequired):
    required_roles = REPORT_ROLES
    message = "Acces refuse : vous n'avez pas acces aux rapports de presence."


def display_name(user: Any) -> str:
    """Nom affichable provenant du modele utilisateur P1."""
    if user is None:
        return ""
    return str(getattr(user, "nom_complet", "") or "")


def user_matricule(user: Any) -> str:
    """Matricule (identifiant metier P1)."""
    if user is None:
        return ""
    return str(getattr(user, "matricule", "") or "")
