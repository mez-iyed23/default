"""Services de la structure académique.

Ces fonctions encapsulent les règles qui ne doivent pas être dupliquées dans
les vues : inscription d'un étudiant, affectation d'un enseignant, et
attribution automatique du rôle de base (A1 / A2).
"""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from audit.constants import AuditAction
from audit.services import log_event
from authorization.services import assign_role
from core.exceptions import ValidationError

from .models import (
    AcademicYear,
    Module,
    Program,
    StudentEnrollment,
    TeachingAssignment,
)

__all__ = [
    "assign_teacher",
    "current_academic_year",
    "enroll_student",
    "modules_for_teacher",
]

STUDENT_ROLE = "A1"
TEACHER_ROLE = "A2"


def current_academic_year() -> AcademicYear | None:
    """Année académique courante, sinon l'année englobant la date du jour."""
    today = timezone.localdate()
    return (
        AcademicYear.objects.filter(is_current=True).first()
        or AcademicYear.objects.filter(
            start_date__lte=today, end_date__gte=today
        ).first()
        or AcademicYear.objects.order_by("-start_date").first()
    )


def enroll_student(
    student,
    program: Program,
    academic_year: AcademicYear,
    *,
    level: int = 1,
    status: str = StudentEnrollment.Status.ACTIVE,
    actor=None,
    request=None,
) -> tuple[StudentEnrollment, bool]:
    """Inscrit un étudiant et garantit qu'il possède le rôle A1."""
    if student is None or program is None or academic_year is None:
        raise ValidationError("Étudiant, parcours et année académique sont obligatoires.")
    if level < 1 or level > max(program.duration_years, 1):
        raise ValidationError(
            {"level": f"Le niveau doit être compris entre 1 et {program.duration_years}."}
        )

    with transaction.atomic():
        enrollment, created = StudentEnrollment.objects.get_or_create(
            student=student,
            program=program,
            academic_year=academic_year,
            defaults={"level": level, "status": status},
        )
        if not created and enrollment.status != status:
            enrollment.status = status
            enrollment.level = level
            enrollment.save(update_fields=["status", "level", "updated_at"])

        # Un étudiant inscrit doit pouvoir accéder à ses données : le rôle A1
        # est attribué une seule fois (idempotent).
        assign_role(
            student,
            STUDENT_ROLE,
            actor=actor,
            program=program,
            reason="Inscription académique",
        )

    if created:
        log_event(
            action=AuditAction.ENROLLMENT_CREATED,
            actor=actor,
            target=enrollment,
            after={
                "student": student.matricule,
                "program": program.code,
                "academic_year": academic_year.label,
                "level": level,
            },
            request=request,
        )
    return enrollment, created


def assign_teacher(
    teacher,
    module: Module,
    academic_year: AcademicYear,
    *,
    responsibility: str = TeachingAssignment.Responsibility.ENSEIGNANT,
    actor=None,
    request=None,
) -> tuple[TeachingAssignment, bool]:
    """Affecte un enseignant à un module et garantit le rôle A2."""
    if teacher is None or module is None or academic_year is None:
        raise ValidationError("Enseignant, module et année académique sont obligatoires.")

    with transaction.atomic():
        assignment, created = TeachingAssignment.objects.get_or_create(
            teacher=teacher,
            module=module,
            academic_year=academic_year,
            defaults={"responsibility": responsibility},
        )
        if not created and assignment.responsibility != responsibility:
            assignment.responsibility = responsibility
            assignment.save(update_fields=["responsibility", "updated_at"])

        assign_role(
            teacher,
            TEACHER_ROLE,
            actor=actor,
            program=module.teaching_unit.program,
            reason="Affectation d'enseignement",
        )

    if created:
        log_event(
            action=AuditAction.TEACHING_ASSIGNED,
            actor=actor,
            target=assignment,
            after={
                "teacher": teacher.matricule,
                "module": module.full_code,
                "academic_year": academic_year.label,
            },
            request=request,
        )
    return assignment, created


def modules_for_teacher(teacher, academic_year: AcademicYear | None = None):
    """Modules enseignés par un enseignant (année courante par défaut)."""
    queryset = Module.objects.filter(teaching_assignments__teacher=teacher)
    year = academic_year or current_academic_year()
    if year is not None:
        queryset = queryset.filter(teaching_assignments__academic_year=year)
    return queryset.select_related("teaching_unit__program").distinct()
