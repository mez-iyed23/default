"""Effets de bord M1 via le socle P1 : audit, notifications, evenements R13.

* audit : ``audit.services.log_event`` (journal append-only P1) ;
* notifications : ``notifications.services.notify`` (aucun systeme parallele),
  categorie « academique », avec ``dedup_key`` pour eviter les doublons ;
* R13 : ``integrations`` (client simule P1, contrat generique ``events.push``),
  emis apres validation de la transaction et sans jamais bloquer M1.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from academic_structure.models import StudentEnrollment
from audit.services import log_event
from notifications.models import Notification
from notifications.services import notify

from .constants import ADMIN_ROLES
from .models import ScheduleSession

logger = logging.getLogger("r2.schedule")

AUDIT_FIELDS = (
    "module_id",
    "teacher_id",
    "room_id",
    "session_type",
    "date",
    "start_time",
    "end_time",
    "group_label",
    "status",
)


def session_snapshot(session: ScheduleSession) -> dict:
    data = {}
    for field in AUDIT_FIELDS:
        value = getattr(session, field)
        data[field] = value.isoformat() if hasattr(value, "isoformat") else value
    return data


def audit(action: str, *, actor, target, before=None, after=None, reason: str = "", request=None, **metadata):
    return log_event(
        action=f"schedule.{action}",
        actor=actor,
        target=target,
        before=before,
        after=after,
        reason=reason,
        metadata=metadata or None,
        request=request,
    )


def cohort_students(program_id: int, level: int, academic_year_id: int):
    """Etudiants actifs d'une promotion (inscriptions P1)."""
    return [
        enrollment.student
        for enrollment in StudentEnrollment.objects.filter(
            program_id=program_id,
            level=level,
            academic_year_id=academic_year_id,
            status=StudentEnrollment.Status.ACTIVE,
            student__is_active=True,
        ).select_related("student")
    ]


def describe_session(session: ScheduleSession) -> str:
    label = f"{session.module.name} ({session.get_session_type_display()})"
    if session.is_makeup:
        label = f"Rattrapage - {label}"
    return (
        f"{label} le {session.date:%d/%m/%Y} de {session.start_time:%H:%M} "
        f"a {session.end_time:%H:%M}, salle {session.room.code}"
    )


def notify_session_audience(
    session: ScheduleSession,
    *,
    title: str,
    message: str,
    dedup: str,
    extra_recipients: Iterable[Any] = (),
    level: str = Notification.Level.INFO,
) -> int:
    """Notifie l'enseignant et les etudiants concernes par une seance."""
    recipients = {session.teacher_id: session.teacher}
    for user in extra_recipients:
        if user is not None:
            recipients.setdefault(user.pk, user)
    for student in cohort_students(session.program_id, session.level, session.academic_year_id):
        recipients.setdefault(student.pk, student)
    for user in recipients.values():
        notify(
            recipient=user,
            category=Notification.Category.ACADEMIQUE,
            level=level,
            title=title,
            message=message,
            target_type="schedule.schedulesession",
            target_id=str(session.pk),
            payload={"session_id": session.pk, "date": session.date.isoformat()},
            dedup_key=f"schedule-{dedup}"[:120],
        )
    return len(recipients)


def program_admins(program, codes=ADMIN_ROLES) -> list:
    """Responsables (N1/N2/N3) dont la portee couvre le parcours."""
    from authorization.models import UserRole

    grants = UserRole.objects.filter(
        is_active=True, role__code__in=tuple(codes)
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    ).select_related("user", "program", "department", "faculty")
    department = program.department
    recipients = {}
    for grant in grants:
        covered = (
            grant.program_id in (None, program.pk)
            and grant.department_id in (None, department.pk)
            and grant.faculty_id in (None, department.faculty_id)
        )
        if covered and grant.user.is_active:
            recipients.setdefault(grant.user_id, grant.user)
    return list(recipients.values())


def notify_program_admins(program, *, title: str, message: str, dedup: str, target=None, level=Notification.Level.WARNING) -> int:
    recipients = program_admins(program)
    for user in recipients:
        notify(
            recipient=user,
            category=Notification.Category.ACADEMIQUE,
            level=level,
            title=title,
            message=message,
            target_type=target._meta.label_lower if target is not None else "",
            target_id=str(target.pk) if target is not None else "",
            dedup_key=f"schedule-{dedup}"[:120],
        )
    return len(recipients)


def push_r13(event_type: str, payload: dict) -> None:
    """Emet un evenement vers R13 (simule) apres validation, sans bloquer M1."""

    def _send():
        try:
            from integrations.services import get_client

            get_client("r13").push_event(event_type, payload)
        except Exception:  # noqa: BLE001 - R13 est informatif : M1 ne doit jamais echouer pour lui
            logger.warning("Evenement R13 %s non transmis.", event_type, exc_info=True)

    transaction.on_commit(_send)


__all__ = [
    "audit",
    "cohort_students",
    "describe_session",
    "notify_session_audience",
    "push_r13",
    "session_snapshot",
]
