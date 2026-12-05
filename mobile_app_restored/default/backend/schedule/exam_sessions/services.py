"""CDC M1 : seances d'examen (EMD) — planification et conflits.

Les EMD partagent le domaine de conflit de l'emploi du temps : une salle ou
une section (parcours + niveau) ne peut pas etre occupee deux fois, que ce
soit par un cours ou par un examen. Une EMD occupe toute la section (RG-06).
"""
from __future__ import annotations

from datetime import date as date_type
from datetime import time

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.exceptions import ConflictError, PermissionDeniedError, ValidationError

from ..constants import BLOCKING_STATUSES, SessionStatus
from ..models import ExamSession, ScheduleSession
from ..permissions import ADMIN_ROLES, admin_program_ids, has_program_role
from ..sessions.services import module_context, validate_period
from ..calendar.services import validate_day


def ensure_exam_admin(actor, program) -> None:
    if not has_program_role(actor, ADMIN_ROLES, program):
        raise PermissionDeniedError("Ce parcours ne fait pas partie de votre perimetre.")


def _blocking_exams():
    return ExamSession.objects.filter(status__in=(SessionStatus.DRAFT, SessionStatus.PUBLISHED))


def exam_conflicts(
    *,
    day: date_type,
    start: time,
    end: time,
    room_id=None,
    program_id=None,
    level=None,
    academic_year_id=None,
    exclude_ids=(),
) -> list[dict]:
    """Conflits bloquants avec les cours et les autres examens."""
    exclude = [pk for pk in exclude_ids if pk]
    conflicts: list[dict] = []

    sessions = (
        ScheduleSession.objects.filter(
            date=day, start_time__lt=end, end_time__gt=start, status__in=BLOCKING_STATUSES
        )
        .exclude(pk__in=exclude)
        .select_related("teacher", "room", "module", "program")
    )
    resource = Q(pk__in=[])
    if room_id:
        resource |= Q(room_id=room_id)
    if program_id:
        resource |= Q(program_id=program_id, level=level, academic_year_id=academic_year_id)
    for other in sessions.filter(resource).order_by("start_time", "pk"):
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
                "source": "session",
                "session_id": other.pk,
                "date": other.date.isoformat(),
                "start_time": other.start_time.strftime("%H:%M"),
                "end_time": other.end_time.strftime("%H:%M"),
                "module": other.module.name,
                "teacher": other.teacher.nom_complet or other.teacher.matricule,
                "room": other.room.code,
                "group": f"{other.program.code} L{other.level}",
                "status": other.status,
            }
        )

    exams = (
        _blocking_exams()
        .filter(date=day, start_time__lt=end, end_time__gt=start)
        .exclude(pk__in=exclude)
        .select_related("room", "module", "program")
    )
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
                "group": f"{other.program.code} L{other.level}",
                "status": other.status,
            }
        )
    return conflicts


def _headcount(program, level, academic_year) -> int:
    from academic_structure.models import StudentEnrollment

    return StudentEnrollment.objects.filter(
        program=program,
        level=level,
        academic_year=academic_year,
        status=StudentEnrollment.Status.ACTIVE,
    ).count()


def _validate(module, day: date_type, start: time, end: time, room) -> dict:
    context = module_context(module)
    validate_day(day, context["academic_year"])
    validate_period(day, start, end, context["semester"])
    if not room.is_active:
        raise ValidationError({"room": ["Cette salle est desactivee."]})
    headcount = _headcount(context["program"], context["level"], context["academic_year"])
    if headcount and room.capacity < headcount:
        raise ValidationError(
            {"room": [f"Capacite insuffisante : {room.capacity} places pour {headcount} etudiants (RG-07)."]}
        )
    return context


def create_exam(*, actor, module, date, start_time, end_time, room, notes="", request=None) -> ExamSession:
    from audit.services import log_event

    context = module_context(module)
    ensure_exam_admin(actor, context["program"])
    _validate(module, date, start_time, end_time, room)
    conflicts = exam_conflicts(
        day=date,
        start=start_time,
        end=end_time,
        room_id=room.pk,
        program_id=context["program"].pk,
        level=context["level"],
        academic_year_id=context["academic_year"].pk,
    )
    if conflicts:
        raise ConflictError(
            "Conflit d'examen : la salle ou la section est deja occupee.",
            details={"conflicts": conflicts},
        )
    with transaction.atomic():
        exam = ExamSession.objects.create(
            academic_year=context["academic_year"],
            module=module,
            program=context["program"],
            level=context["level"],
            date=date,
            start_time=start_time,
            end_time=end_time,
            room=room,
            notes=notes or "",
            status=SessionStatus.DRAFT,
            created_by=actor if actor and actor.pk else None,
        )
        log_event(
            action="schedule.exam_created",
            actor=actor,
            target=exam,
            after={
                "module": module.code,
                "program": context["program"].code,
                "date": date.isoformat(),
                "start_time": start_time.strftime("%H:%M"),
                "room": room.code,
            },
            request=request,
        )
    return exam


def update_exam(*, actor, exam, data: dict, request=None) -> ExamSession:
    from audit.services import log_event

    ensure_exam_admin(actor, exam.program)
    if exam.status != SessionStatus.DRAFT:
        raise ConflictError("Un examen publie ne peut plus etre modifie.")
    before = {
        "date": exam.date.isoformat(),
        "start_time": exam.start_time.strftime("%H:%M"),
        "end_time": exam.end_time.strftime("%H:%M"),
        "room": exam.room_id,
    }
    day = data.get("date", exam.date)
    start = data.get("start_time", exam.start_time)
    end = data.get("end_time", exam.end_time)
    room = data.get("room", exam.room)
    _validate(exam.module, day, start, end, room)
    conflicts = exam_conflicts(
        day=day,
        start=start,
        end=end,
        room_id=room.pk,
        program_id=exam.program_id,
        level=exam.level,
        academic_year_id=exam.academic_year_id,
        exclude_ids=[exam.pk],
    )
    if conflicts:
        raise ConflictError(
            "Conflit d'examen : la salle ou la section est deja occupee.",
            details={"conflicts": conflicts},
        )
    with transaction.atomic():
        exam.date = day
        exam.start_time = start
        exam.end_time = end
        exam.room = room
        exam.notes = data.get("notes", exam.notes)
        exam.save(update_fields=["date", "start_time", "end_time", "room", "notes", "updated_at"])
        log_event(
            action="schedule.exam_updated",
            actor=actor,
            target=exam,
            before=before,
            after={"date": day.isoformat(), "start_time": start.strftime("%H:%M"), "room": room.pk},
            request=request,
        )
    return exam


def publish_exam(*, actor, exam, request=None) -> ExamSession:
    from audit.services import log_event

    ensure_exam_admin(actor, exam.program)
    if exam.status == SessionStatus.PUBLISHED:
        return exam
    conflicts = exam_conflicts(
        day=exam.date,
        start=exam.start_time,
        end=exam.end_time,
        room_id=exam.room_id,
        program_id=exam.program_id,
        level=exam.level,
        academic_year_id=exam.academic_year_id,
        exclude_ids=[exam.pk],
    )
    if conflicts:
        raise ConflictError("Conflit d'examen : publication impossible.", details={"conflicts": conflicts})
    exam.status = SessionStatus.PUBLISHED
    exam.published_at = timezone.now()
    exam.save(update_fields=["status", "published_at", "updated_at"])
    log_event(
        action="schedule.exam_published",
        actor=actor,
        target=exam,
        after={"module": exam.module.code, "program": exam.program.code, "date": exam.date.isoformat()},
        request=request,
    )
    return exam


def delete_exam(*, actor, exam, request=None) -> None:
    from audit.services import log_event

    ensure_exam_admin(actor, exam.program)
    if exam.status == SessionStatus.PUBLISHED:
        raise ConflictError("Un examen publie ne peut pas etre supprime.")
    with transaction.atomic():
        snapshot = {"module": exam.module.code, "date": exam.date.isoformat()}
        exam.delete()
        log_event(action="schedule.exam_deleted", actor=actor, target=None, before=snapshot, request=request)


def visible_exams(queryset, user):
    """Restreint les examens a ce que l'utilisateur peut consulter."""
    if not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return queryset.none()
    if getattr(user, "is_superuser", False):
        return queryset
    from authorization.services import has_any_role

    from ..constants import STUDENT, TEACHER
    from academic_structure.models import StudentEnrollment, TeachingAssignment

    scope = admin_program_ids(user)
    condition = Q(pk__in=[])
    if scope is None:
        return queryset
    if scope:
        condition |= Q(program_id__in=scope)
    if has_any_role(user, (TEACHER,)):
        modules = TeachingAssignment.objects.filter(teacher=user).values_list("module_id", flat=True)
        condition |= Q(module_id__in=modules)
    if has_any_role(user, (STUDENT,)):
        cohorts = StudentEnrollment.objects.filter(
            student=user, status=StudentEnrollment.Status.ACTIVE
        ).values_list("program_id", "level", "academic_year_id")
        cohort_q = Q(pk__in=[])
        for program_id, level, year_id in cohorts:
            cohort_q |= Q(program_id=program_id, level=level, academic_year_id=year_id)
        condition |= cohort_q & Q(status=SessionStatus.PUBLISHED)
    return queryset.filter(condition).distinct()


__all__ = [
    "create_exam",
    "delete_exam",
    "ensure_exam_admin",
    "exam_conflicts",
    "publish_exam",
    "update_exam",
    "visible_exams",
]
