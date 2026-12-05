"""Rattrapages : une seance annulee est remplacee par une nouvelle seance.

* l'enseignant de la seance annulee (A2) **demande** un rattrapage : la seance
  est creee au statut « demande » apres controle des conflits ;
* N1/N2/N3 (portee du parcours) **valide** (re-controle des conflits sous
  verrou, publication immediate et notification) ou **refuse** (motif) ;
* N1/N2/N3 peut aussi programmer directement un rattrapage, publie d'emblee.

Le rattrapage reutilise ``ScheduleSession`` (aucun systeme parallele) et
herite du module, du groupe et du type de la seance d'origine.
"""
from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from core.exceptions import ConflictError, PermissionDeniedError

from .. import events
from ..calendar.services import validate_day
from ..conflict_detection.services import lock_slots, raise_if_conflicts
from ..constants import ADMIN_ROLES, TEACHER, SessionStatus
from ..models import ScheduleSession
from ..permissions import has_program_role, has_role
from ..sessions.services import (
    _lock,
    conflicts_for,
    expected_headcount,
    module_context,
    slot_of,
    validate_period,
    validate_room,
    validate_teacher,
)

ACTIVE_MAKEUP = (SessionStatus.DRAFT, SessionStatus.PUBLISHED, SessionStatus.REQUESTED)


def create_makeup(*, actor, original: ScheduleSession, data: dict, request=None) -> ScheduleSession:
    """Demande (enseignant) ou programme (N1/N2/N3) le rattrapage d'une seance annulee."""
    reason = (data.get("reason") or "").strip()
    if not reason:
        raise ValidationError({"reason": ["Le motif du rattrapage est obligatoire."]})
    with transaction.atomic():
        original = _lock(original)
        is_admin = has_program_role(actor, ADMIN_ROLES, original.program)
        is_owner = original.teacher_id == actor.pk and has_role(actor, (TEACHER,))
        if not (is_admin or is_owner):
            raise PermissionDeniedError(
                "Seul l'enseignant de la seance ou un responsable du parcours peut programmer un rattrapage."
            )
        if original.is_makeup:
            raise ConflictError("Un rattrapage ne se rattrape pas : annulez-le et rattrapez la seance d'origine.")
        if original.status != SessionStatus.CANCELLED:
            raise ConflictError("Seule une seance annulee peut faire l'objet d'un rattrapage.")
        if original.makeups.filter(status__in=ACTIVE_MAKEUP).exists():
            raise ConflictError("Un rattrapage est deja programme ou demande pour cette seance.")

        day, start, end = data.get("date"), data.get("start_time"), data.get("end_time")
        if day is not None and day < timezone.localdate():
            raise ValidationError({"date": ["Un rattrapage ne peut pas etre programme dans le passe."]})
        context = module_context(original.module)
        validate_period(day, start, end, context["semester"])
        validate_day(day, context["academic_year"])
        room = validate_room(
            data.get("room") or original.room,
            [day],
            program=context["program"],
            session_type=original.session_type,
            headcount=expected_headcount(
                context["program"], context["level"], context["academic_year"], original.group_label
            ),
        )
        teacher = original.teacher
        if is_admin and data.get("teacher") is not None:
            teacher = data["teacher"]
        validate_teacher(teacher, original.module, context["academic_year"])

        candidate = {
            **context,
            "module": original.module,
            "teacher": teacher,
            "room": room,
            "session_type": original.session_type,
            "group_label": original.group_label,
            "date": day,
            "start_time": start,
            "end_time": end,
        }
        lock_slots([slot_of(candidate)])
        raise_if_conflicts(conflicts_for(candidate))

        direct = is_admin
        now = timezone.now()
        try:
            with transaction.atomic():
                makeup = ScheduleSession.objects.create(
                    **candidate,
                    notes=(data.get("notes") or "")[:255],
                    is_makeup=True,
                    original_session=original,
                    makeup_reason=reason[:255],
                    status=SessionStatus.PUBLISHED if direct else SessionStatus.REQUESTED,
                    published_at=now if direct else None,
                    decided_by=actor if direct else None,
                    created_by=actor,
                    updated_by=actor,
                )
        except IntegrityError:
            raise ConflictError("Un rattrapage est deja programme ou demande pour cette seance.") from None

        events.audit(
            "makeup_scheduled" if direct else "makeup_requested",
            actor=actor,
            target=makeup,
            after=events.session_snapshot(makeup),
            reason=reason,
            request=request,
            original_session=original.pk,
        )
        if direct:
            _announce(makeup)
    return makeup


def decide_makeup(*, actor, makeup: ScheduleSession, approve: bool, reason: str = "", request=None) -> ScheduleSession:
    """Valide ou refuse une demande de rattrapage."""
    if not approve and not (reason or "").strip():
        raise ValidationError({"reason": ["Un motif est obligatoire pour refuser un rattrapage."]})
    with transaction.atomic():
        makeup = _lock(makeup)
        if not makeup.is_makeup:
            raise ValidationError("Cette seance n'est pas un rattrapage.")
        if not has_program_role(actor, ADMIN_ROLES, makeup.program):
            raise PermissionDeniedError("Ce parcours ne fait pas partie de votre perimetre.")
        if makeup.status != SessionStatus.REQUESTED:
            raise ConflictError(
                f"Cette demande de rattrapage est deja traitee (statut « {makeup.get_status_display()} »)."
            )
        before = events.session_snapshot(makeup)
        makeup.decided_by = actor
        makeup.decision_reason = (reason or "").strip()[:255]
        makeup.updated_by = actor
        if approve:
            candidate = {
                "date": makeup.date,
                "start_time": makeup.start_time,
                "end_time": makeup.end_time,
                "teacher": makeup.teacher,
                "room": makeup.room,
                "program": makeup.program,
                "level": makeup.level,
                "academic_year": makeup.academic_year,
                "group_label": makeup.group_label,
            }
            validate_room(
                makeup.room,
                [makeup.date],
                program=makeup.program,
                session_type=makeup.session_type,
                headcount=expected_headcount(
                    makeup.program, makeup.level, makeup.academic_year, makeup.group_label
                ),
            )
            lock_slots([slot_of(candidate)])
            raise_if_conflicts(conflicts_for(candidate, exclude_ids=[makeup.pk]))
            makeup.status = SessionStatus.PUBLISHED
            makeup.published_at = timezone.now()
        else:
            makeup.status = SessionStatus.REJECTED
        makeup.save()
        events.audit(
            "makeup_approved" if approve else "makeup_rejected",
            actor=actor,
            target=makeup,
            before=before,
            after=events.session_snapshot(makeup),
            reason=reason,
            request=request,
        )
        if approve:
            _announce(makeup)
        else:
            from notifications.services import notify

            notify(
                recipient=makeup.teacher,
                category="academique",
                level="warning",
                title="Rattrapage refuse",
                message=f"Votre demande de rattrapage ({events.describe_session(makeup)}) est refusee. Motif : {reason}",
                target_type="schedule.schedulesession",
                target_id=str(makeup.pk),
                dedup_key=f"schedule-makeup-rejected-{makeup.pk}",
            )
    return makeup


def _announce(makeup: ScheduleSession) -> None:
    events.notify_session_audience(
        makeup,
        title="Seance de rattrapage programmee",
        message=f"Rattrapage programme : {events.describe_session(makeup)}.",
        dedup=f"makeup-{makeup.pk}",
    )
    events.push_r13(
        "schedule.makeup.published",
        {"session_id": makeup.pk, "original_session_id": makeup.original_session_id},
    )
