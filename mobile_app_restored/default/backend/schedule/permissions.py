"""Regles d'acces du module M1, construites sur le RBAC P1 (aucune logique parallele).

* A1 (etudiant) : seances publiees (ou publiees puis annulees) de ses promotions ;
* A2 (enseignant) : ses seances publiees + ses demandes de rattrapage ;
* N1 / N2 / N3 : toutes les seances des parcours de leur portee, brouillons compris ;
* ecriture : N1/N2/N3 dans la portee du parcours ; correction d'un emploi du
  temps publie et validation des publications : N2/N3 (comme le workflow P1).
"""
from __future__ import annotations

from typing import Any, Iterable

from django.apps import apps
from django.db.models import Q, QuerySet

from academic_structure.models import Program, StudentEnrollment
from authorization.services import active_grants, has_any_role
from core.exceptions import PermissionDeniedError

from .constants import ADMIN_ROLES, CORRECTION_ROLES, STUDENT, SUPPORT, TEACHER, PublicationStatus, SessionStatus


def _authenticated(user: Any) -> bool:
    return bool(user is not None and getattr(user, "is_authenticated", False) and user.is_active)


def is_superuser(user: Any) -> bool:
    return _authenticated(user) and bool(getattr(user, "is_superuser", False))


def has_role(user: Any, codes: Iterable[str]) -> bool:
    return _authenticated(user) and has_any_role(user, tuple(codes))


def has_program_role(user: Any, codes: Iterable[str], program: Program) -> bool:
    """Role detenu dans la portee du parcours (global, faculte, departement ou parcours)."""
    if not _authenticated(user):
        return False
    department = program.department
    return has_any_role(
        user,
        tuple(codes),
        program=program,
        department=department,
        faculty=department.faculty,
    )


def admin_program_ids(user: Any, codes: Iterable[str] = ADMIN_ROLES) -> set[int] | None:
    """Parcours administres. ``None`` = portee globale ; ensemble vide = aucun."""
    if not _authenticated(user):
        return set()
    if is_superuser(user):
        return None
    program_ids: set[int] = set()
    for grant in active_grants(user).filter(role__code__in=tuple(codes)):
        if grant.program_id:
            program_ids.add(grant.program_id)
        elif grant.department_id:
            program_ids.update(
                Program.objects.filter(department_id=grant.department_id).values_list("id", flat=True)
            )
        elif grant.faculty_id:
            program_ids.update(
                Program.objects.filter(department__faculty_id=grant.faculty_id).values_list("id", flat=True)
            )
        else:
            return None
    return program_ids


def ensure_program_admin(user: Any, program: Program, codes: Iterable[str] = ADMIN_ROLES) -> None:
    if not has_program_role(user, codes, program):
        raise PermissionDeniedError("Ce parcours ne fait pas partie de votre perimetre.")


def visible_sessions(queryset: QuerySet, user: Any) -> QuerySet:
    """Restreint un queryset de seances a ce que l'utilisateur peut voir."""
    if not _authenticated(user):
        return queryset.none()
    admin_scope = admin_program_ids(user)
    if admin_scope is None:
        return queryset

    published = Q(status=SessionStatus.PUBLISHED) | Q(
        status=SessionStatus.CANCELLED, published_at__isnull=False
    )
    condition = Q(pk__in=[])
    if admin_scope:
        condition |= Q(program_id__in=admin_scope)
    if has_any_role(user, (TEACHER,)):
        condition |= Q(teacher=user) & (
            published | Q(status__in=(SessionStatus.REQUESTED, SessionStatus.REJECTED))
        )
    if has_any_role(user, (STUDENT,)):
        cohorts = StudentEnrollment.objects.filter(
            student=user, status=StudentEnrollment.Status.ACTIVE
        ).values_list("program_id", "level", "academic_year_id")
        cohort_q = Q(pk__in=[])
        for program_id, level, year_id in cohorts:
            cohort_q |= Q(program_id=program_id, level=level, academic_year_id=year_id)
        condition |= cohort_q & published
    if has_any_role(user, (SUPPORT,)):
        # CDC §3 : A3 (ATS) a un acces lecture seule a l'EDT, sans perimetre
        # de departement/parcours (role attribue sans portee, cf. seed_demo).
        condition |= published
    return queryset.filter(condition)


def can_read_schedule(user: Any) -> bool:
    return is_superuser(user) or has_role(user, (STUDENT, TEACHER, SUPPORT, *ADMIN_ROLES))


def _has_attendance_sheet(session) -> bool:
    flag = getattr(session, "has_attendance_sheet", None)
    if flag is not None:
        return bool(flag)
    if not apps.is_installed("attendance"):
        return False
    return apps.get_model("attendance", "AttendanceSession").objects.filter(timetable_session_id=session.pk).exists()


def move_permission(user: Any, session, cache: dict | None = None) -> dict:
    """Indication (non autoritaire) : l'utilisateur peut-il deplacer la seance ?

    Reprend les regles de ``update_session`` pour que l'interface ne propose
    que des deplacements que le serveur acceptera ; le PATCH reste seul juge.
    ``cache`` evite de refaire les memes requetes pour une liste de seances.
    """
    cache = {} if cache is None else cache

    def deny(reason: str) -> dict:
        return {"allowed": False, "requires_reason": False, "reason": reason}

    if "is_admin" not in cache:
        cache["is_admin"] = is_superuser(user) or has_role(user, ADMIN_ROLES)
    if not cache["is_admin"]:
        return deny("Consultation seule.")

    def program_role(codes) -> bool:
        key = (tuple(codes), session.program_id)
        if key not in cache:
            cache[key] = has_program_role(user, codes, session.program)
        return cache[key]

    sheet = "Une feuille de presence (P3) existe deja : la seance ne peut plus etre deplacee."
    if session.status == SessionStatus.DRAFT:
        if not program_role(ADMIN_ROLES):
            return deny("Ce parcours ne fait pas partie de votre perimetre.")
        if "frozen" not in cache:
            from .models import TimetablePublication

            frozen = set()
            for ids in TimetablePublication.objects.filter(status=PublicationStatus.PENDING).values_list(
                "session_ids", flat=True
            ):
                frozen.update(ids or [])
            cache["frozen"] = frozen
        if session.pk in cache["frozen"]:
            return deny("Seance en cours de validation pour publication.")
        if _has_attendance_sheet(session):
            return deny(sheet)
        return {"allowed": True, "requires_reason": False, "reason": ""}
    if session.status == SessionStatus.PUBLISHED:
        if not program_role(CORRECTION_ROLES):
            return deny("Emploi du temps publie : seule une correction N2/N3 motivee est possible.")
        if _has_attendance_sheet(session):
            return deny(sheet)
        return {"allowed": True, "requires_reason": True, "reason": ""}
    return deny(f"Une seance au statut « {session.get_status_display()} » ne peut pas etre deplacee.")
