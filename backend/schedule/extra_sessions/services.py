"""Cours supplementaires : l'enseignant demande une seance au departement.

Contrairement au rattrapage, un cours supplementaire ne remplace aucune seance
annulee : c'est une seance **en plus**, demandee par l'enseignant (A2) puis
acceptee ou refusee par le departement (N1/N2/N3 sur la portee du parcours).

Le circuit reutilise ``ScheduleSession`` (aucun systeme parallele) :

* creation au statut ``REQUESTED`` pour une demande d'enseignant, ou
  ``PUBLISHED`` quand un responsable la programme directement ;
* validation N1 : re-controle des conflits sous verrou, publication immediate,
  notification de l'enseignant et des etudiants ;
* refus : motif obligatoire, notification de l'enseignant.
"""
from __future__ import annotations

from django.db import transaction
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
    conflicts_for,
    expected_headcount,
    module_context,
    slot_of,
    validate_period,
    validate_room,
    validate_teacher,
)


def create_extra(*, actor, data: dict, request=None) -> ScheduleSession:
    """Cree une demande de cours supplementaire (ou la programme si N1/N2/N3)."""
    reason = (data.get("reason") or data.get("extra_reason") or "").strip()
    if not reason:
        raise ValidationError({"reason": ["Le motif du cours supplementaire est obligatoire."]})

    module = data["module"]
    context = module_context(module)
    is_admin = has_program_role(actor, ADMIN_ROLES, context["program"])
    if not is_admin and not has_role(actor, (TEACHER,)):
        raise PermissionDeniedError(
            "Seul l'enseignant ou un responsable du parcours peut demander un cours supplementaire."
        )

    teacher = data.get("teacher") or actor
    if not is_admin and teacher.pk != actor.pk:
        raise PermissionDeniedError(
            "Un enseignant ne peut demander un cours supplementaire que pour lui-meme."
        )

    day = data.get("date")
    start = data.get("start_time")
    end = data.get("end_time")
    if day is None or start is None or end is None:
        raise ValidationError({"date": ["La date et les horaires du cours supplementaire sont obligatoires."]})
    if day < timezone.localdate():
        raise ValidationError({"date": ["Un cours supplementaire ne peut pas etre programme dans le passe."]})

    validate_period(day, start, end, context["semester"])
    validate_day(day, context["academic_year"])
    validate_teacher(teacher, module, context["academic_year"])
    session_type = data.get("session_type") or "CM"
    room = validate_room(
        data["room"],
        [day],
        program=context["program"],
        session_type=session_type,
        headcount=expected_headcount(
            context["program"], context["level"], context["academic_year"], data.get("group_label") or ""
        ),
    )

    candidate = {
        **context,
        "module": module,
        "teacher": teacher,
        "room": room,
        "session_type": session_type,
        "group_label": (data.get("group_label") or "")[:16],
        "date": day,
        "start_time": start,
        "end_time": end,
    }
    lock_slots([slot_of(candidate)])
    raise_if_conflicts(conflicts_for(candidate))

    direct = is_admin
    now = timezone.now()
    extra = ScheduleSession.objects.create(
        **candidate,
        notes=(data.get("notes") or "")[:255],
        is_extra=True,
        extra_reason=reason[:255],
        status=SessionStatus.PUBLISHED if direct else SessionStatus.REQUESTED,
        published_at=now if direct else None,
        decided_by=actor if direct else None,
        created_by=actor,
        updated_by=actor,
    )
    events.audit(
        "extra_class_scheduled" if direct else "extra_class_requested",
        actor=actor,
        target=extra,
        after=events.session_snapshot(extra),
        reason=reason,
        request=request,
    )
    if direct:
        _announce(extra)
    else:
        events.notify_program_admins(
            extra.program,
            title="Demande de cours supplementaire",
            message=(
                f"{events.describe_session(extra)} - demande par "
                f"{extra.teacher.nom_complet or extra.teacher.matricule}. Motif : {reason}"
            ),
            dedup=f"extra-class-request-{extra.pk}",
            target=extra,
        )
    return extra


def decide_extra(*, actor, extra: ScheduleSession, approve: bool, reason: str = "", request=None) -> ScheduleSession:
    """Valide (publication + notification) ou refuse (motif) un cours supplementaire."""
    if not approve and not (reason or "").strip():
        raise ValidationError({"reason": ["Un motif est obligatoire pour refuser un cours supplementaire."]})

    with transaction.atomic():
        extra = ScheduleSession.objects.select_for_update().select_related(
            "module", "program__department__faculty", "teacher", "room", "semester", "academic_year"
        ).get(pk=extra.pk)
        if not extra.is_extra:
            raise ValidationError("Cette seance n'est pas un cours supplementaire.")
        if not has_program_role(actor, ADMIN_ROLES, extra.program):
            raise PermissionDeniedError("Ce parcours ne fait pas partie de votre perimetre.")
        if extra.status != SessionStatus.REQUESTED:
            raise ConflictError(
                f"Cette demande est deja traitee (statut « {extra.get_status_display()} »)."
            )

        before = events.session_snapshot(extra)
        extra.decided_by = actor
        extra.decision_reason = (reason or "").strip()[:255]
        extra.updated_by = actor
        if approve:
            validate_room(
                extra.room,
                [extra.date],
                program=extra.program,
                session_type=extra.session_type,
                headcount=expected_headcount(
                    extra.program, extra.level, extra.academic_year, extra.group_label
                ),
            )
            lock_slots(
                [
                    slot_of(
                        {
                            "date": extra.date,
                            "start_time": extra.start_time,
                            "end_time": extra.end_time,
                            "teacher": extra.teacher,
                            "room": extra.room,
                            "program": extra.program,
                            "level": extra.level,
                            "academic_year": extra.academic_year,
                            "group_label": extra.group_label,
                        }
                    )
                ]
            )
            raise_if_conflicts(conflicts_for(
                {
                    "date": extra.date,
                    "start_time": extra.start_time,
                    "end_time": extra.end_time,
                    "teacher": extra.teacher,
                    "room": extra.room,
                    "program": extra.program,
                    "level": extra.level,
                    "academic_year": extra.academic_year,
                    "group_label": extra.group_label,
                },
                exclude_ids=[extra.pk],
            ))
            extra.status = SessionStatus.PUBLISHED
            extra.published_at = timezone.now()
        else:
            extra.status = SessionStatus.REJECTED

        extra.save()
        events.audit(
            "extra_class_approved" if approve else "extra_class_rejected",
            actor=actor,
            target=extra,
            before=before,
            after=events.session_snapshot(extra),
            reason=reason,
            request=request,
        )
        if approve:
            _announce(extra)
        else:
            from notifications.services import notify

            notify(
                recipient=extra.teacher,
                category="academique",
                level="warning",
                title="Cours supplementaire refuse",
                message=(
                    f"Votre demande de cours supplementaire ({events.describe_session(extra)}) "
                    f"est refusee. Motif : {reason}"
                ),
                target_type="schedule.schedulesession",
                target_id=str(extra.pk),
                dedup_key=f"schedule-extra-rejected-{extra.pk}",
            )
    return extra


def _announce(extra: ScheduleSession) -> None:
    events.notify_session_audience(
        extra,
        title="Cours supplementaire programme",
        message=f"Cours supplementaire programme : {events.describe_session(extra)}.",
        dedup=f"extra-class-{extra.pk}",
    )
    events.push_r13(
        "schedule.extra_class.published",
        {"session_id": extra.pk, "module_id": extra.module_id, "date": extra.date.isoformat()},
    )
