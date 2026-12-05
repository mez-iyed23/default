"""Publication de l'emploi du temps d'un semestre, via le circuit de validation P1.

1. N1/N2/N3 (portee du parcours) demande la publication : un
   ``WorkflowRequest`` de type ``schedule_publication`` est cree (P1) et la
   liste des seances en brouillon est figee dans la demande.
2. N2/N3 valide ou rejette, soit par ``/schedule/publications/{id}/approve/``,
   soit directement par ``/workflows/{id}/approve/`` (P1) : dans les deux cas
   le signal ``post_save`` du workflow applique la decision (voir
   ``schedule.signals``), dans la meme transaction que la decision.
3. A la validation, les seances figees passent « publiees » (donc
   verrouillees), etudiants et enseignants concernes sont notifies et un
   evenement est emis vers R13.
"""
from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from core.exceptions import ConflictError
from notifications.models import Notification
from notifications.services import notify
from workflows.models import WorkflowRequest
from workflows.services import approve_request, cancel_request, reject_request, submit_request

from .. import events
from ..conflict_detection.services import lock_slots, raise_if_conflicts
from ..constants import (
    ADMIN_ROLES,
    COURSE_WRITE_ROLES,
    PUBLICATION_APPROVER_ROLES,
    PublicationStatus,
    SessionStatus,
)
from ..models import ScheduleSession, TimetablePublication
from ..permissions import ensure_program_admin
from ..sessions.services import conflicts_for, slot_of

TARGET_TYPE = "schedule.timetablepublication"


def _slot(session: ScheduleSession) -> dict:
    return slot_of(
        {
            "date": session.date,
            "teacher": session.teacher,
            "room": session.room,
            "program": session.program,
            "level": session.level,
            "academic_year": session.academic_year,
        }
    )


def _blocking_conflicts(sessions) -> list[dict]:
    """E-05 : conflits bloquants d'un lot de brouillons prêt à être publié.

    Chaque séance est contrôlée contre les autres séances occupantes (et les
    EMD) : un conflit enseignant, salle, groupe, capacité ou type de salle
    empêche la publication.
    """
    conflits: list[dict] = []
    for session in sessions:
        for conflit in conflicts_for(
            {
                "date": session.date,
                "start_time": session.start_time,
                "end_time": session.end_time,
                "teacher": session.teacher,
                "room": session.room,
                "program": session.program,
                "level": session.level,
                "academic_year": session.academic_year,
                "group_label": session.group_label,
            },
            exclude_ids=[session.pk],
        ):
            conflits.append({**conflit, "session_id_controlee": session.pk})
    return conflits


def request_publication(*, actor, semester, comment: str = "", request=None) -> TimetablePublication:
    program = semester.program
    ensure_program_admin(actor, program, COURSE_WRITE_ROLES)
    with transaction.atomic():
        drafts = list(
            ScheduleSession.objects.select_for_update()
            .filter(semester=semester, status=SessionStatus.DRAFT)
            .select_related("teacher", "room", "program", "academic_year")
            .order_by("date", "start_time")
        )
        if not drafts:
            raise ValidationError({"semester": ["Aucune seance en brouillon a publier pour ce semestre."]})
        # E-05 : la publication est impossible tant qu'un conflit bloquant
        # subsiste. Premier contrôle ici pour échouer tôt et afficher le
        # rapport avant même la demande de validation ; le second contrôle,
        # autoritaire, a lieu juste avant la publication (voir ``_publish``).
        raise_if_conflicts(_blocking_conflicts(drafts))
        if TimetablePublication.objects.filter(semester=semester, status=PublicationStatus.PENDING).exists():
            raise ConflictError("Une demande de publication est deja en attente pour ce semestre.")
        try:
            with transaction.atomic():
                publication = TimetablePublication.objects.create(
                    semester=semester,
                    program=program,
                    session_ids=[session.pk for session in drafts],
                    comment=(comment or "").strip()[:255],
                    requested_by=actor,
                )
        except IntegrityError:
            raise ConflictError("Une demande de publication est deja en attente pour ce semestre.") from None
        workflow = submit_request(
            actor=actor,
            request_type=WorkflowRequest.Type.SCHEDULE_PUBLICATION,
            title=f"Publication de l'emploi du temps {program.code} - {semester}",
            description=publication.comment,
            payload={"publication_id": publication.pk, "semester_id": semester.pk, "sessions": len(drafts)},
            target_type=TARGET_TYPE,
            target_id=str(publication.pk),
            request=request,
        )
        publication.workflow = workflow
        publication.save(update_fields=["workflow", "updated_at"])
        events.audit(
            "publication_requested",
            actor=actor,
            target=publication,
            after={"semester_id": semester.pk, "sessions": len(drafts)},
            request=request,
        )
    return publication


def publish_timetable(*, actor, semester, comment: str = "", request=None) -> TimetablePublication:
    """Publication directe par un responsable (CDC §3 / §9 étape 4).

    Le CDC attribue la publication au chef de département (« N1 construit et
    publie l'EDT ») : N1 publie son département en une action, sans exiger une
    validation N2 qui n'existe nulle part dans le cahier des charges. La
    portée reste celle de ``ensure_program_admin`` (un N1 d'un autre
    département est refusé) et la revalidation E-05 a lieu dans ``_publish``.
    """
    program = semester.program
    ensure_program_admin(actor, program, COURSE_WRITE_ROLES)
    with transaction.atomic():
        drafts = list(
            ScheduleSession.objects.select_for_update()
            .filter(semester=semester, status=SessionStatus.DRAFT)
            .select_related("teacher", "room", "program", "academic_year")
            .order_by("date", "start_time")
        )
        if not drafts:
            raise ValidationError(
                {"semester": ["Aucune seance en brouillon a publier pour ce semestre."]}
            )
        if TimetablePublication.objects.filter(
            semester=semester, status=PublicationStatus.PENDING
        ).exists():
            raise ConflictError("Une demande de publication est deja en attente pour ce semestre.")
        publication = TimetablePublication.objects.create(
            semester=semester,
            program=program,
            session_ids=[session.pk for session in drafts],
            comment=(comment or "").strip()[:255],
            requested_by=actor,
            decided_by=actor,
            decided_at=timezone.now(),
            decision_reason="Publication directe (N1/N2/N3)",
        )
        _publish(publication)
        events.audit(
            "publication_direct",
            actor=actor,
            target=publication,
            after={"semester_id": semester.pk, "published": publication.published_count},
            request=request,
        )
    return publication


def _ensure_decider(actor, publication: TimetablePublication) -> None:
    ensure_program_admin(actor, publication.program, PUBLICATION_APPROVER_ROLES)


def approve_publication(*, actor, publication: TimetablePublication, reason: str = "", request=None):
    _ensure_decider(actor, publication)
    if publication.status != PublicationStatus.PENDING or publication.workflow is None:
        raise ConflictError("Cette demande de publication n'est plus en attente.")
    approve_request(publication.workflow, actor=actor, reason=reason, request=request)
    publication.refresh_from_db()
    return publication


def reject_publication(*, actor, publication: TimetablePublication, reason: str, request=None):
    if not (reason or "").strip():
        raise ValidationError({"reason": ["Un motif est obligatoire pour rejeter une publication."]})
    _ensure_decider(actor, publication)
    if publication.status != PublicationStatus.PENDING or publication.workflow is None:
        raise ConflictError("Cette demande de publication n'est plus en attente.")
    reject_request(publication.workflow, actor=actor, reason=reason, request=request)
    publication.refresh_from_db()
    return publication


def cancel_publication(*, actor, publication: TimetablePublication, reason: str = "", request=None):
    if publication.status != PublicationStatus.PENDING or publication.workflow is None:
        raise ConflictError("Cette demande de publication n'est plus en attente.")
    cancel_request(publication.workflow, actor=actor, reason=reason, request=request)
    publication.refresh_from_db()
    return publication


# --------------------------------------------------------------------------- decision P1
def publication_scope(workflow: WorkflowRequest) -> dict | None:
    """Portee de decision P1 d'une demande ``schedule_publication`` : son parcours.

    Enregistre aupres de ``workflows.services`` : la validation via l'endpoint
    generique P1 (``/workflows/{id}/approve/``) exige alors un N2 de la faculte
    du parcours (ou un N3 global), comme l'endpoint M1.
    """
    if workflow.target_type != TARGET_TYPE:
        return None
    try:
        publication_id = int(workflow.target_id)
    except (TypeError, ValueError):
        return None
    publication = (
        TimetablePublication.objects.select_related("program__department__faculty")
        .filter(pk=publication_id)
        .first()
    )
    return {"program": publication.program} if publication else None


def apply_workflow_decision(workflow: WorkflowRequest) -> None:
    """Applique la decision d'un workflow ``schedule_publication`` (appele par signal)."""
    with transaction.atomic():
        publication = (
            TimetablePublication.objects.select_for_update()
            .filter(workflow=workflow, status=PublicationStatus.PENDING)
            .first()
        )
        if publication is None:
            return
        publication.decided_by = workflow.decided_by
        publication.decided_at = workflow.decided_at or timezone.now()
        publication.decision_reason = (workflow.decision_reason or "")[:255]
        if workflow.status == WorkflowRequest.Status.APPROVED:
            _publish(publication)
        elif workflow.status == WorkflowRequest.Status.REJECTED:
            publication.status = PublicationStatus.REJECTED
            publication.save()
            events.audit("publication_rejected", actor=workflow.decided_by, target=publication,
                         reason=publication.decision_reason)
        elif workflow.status == WorkflowRequest.Status.CANCELLED:
            publication.status = PublicationStatus.CANCELLED
            publication.save()
            events.audit("publication_cancelled", actor=workflow.decided_by, target=publication)


def _publish(publication: TimetablePublication) -> None:
    now = timezone.now()
    sessions = list(
        ScheduleSession.objects.select_for_update(of=("self",))
        .filter(pk__in=publication.session_ids or [], semester=publication.semester, status=SessionStatus.DRAFT)
        .select_related("module", "room", "teacher", "program", "academic_year")
    )
    # E-05 / E-08 : revalidation finale, dans la transaction de publication.
    # Un contrôle réussi à la demande ne vaut plus après un délai : un autre
    # responsable a pu créer ou déplacer une séance entre-temps. Les verrous
    # consultatifs portent sur les ressources (enseignant, salle, groupe,
    # date) et sont pris dans un ordre stable pour éviter les interblocages.
    lock_slots([_slot(session) for session in sessions])
    raise_if_conflicts(_blocking_conflicts(sessions))
    ScheduleSession.objects.filter(pk__in=[s.pk for s in sessions]).update(
        status=SessionStatus.PUBLISHED, published_at=now, updated_at=now
    )
    publication.status = PublicationStatus.PUBLISHED
    publication.published_count = len(sessions)
    publication.save()

    semester = publication.semester
    title = "Emploi du temps publie"
    message = (
        f"L'emploi du temps {publication.program.code} - {semester} est publie "
        f"({len(sessions)} seance(s)). Consultez votre emploi du temps."
    )
    recipients = {}
    cohorts = {(s.program_id, s.level, s.academic_year_id) for s in sessions}
    for program_id, level, year_id in cohorts:
        for student in events.cohort_students(program_id, level, year_id):
            recipients.setdefault(student.pk, student)
    for session in sessions:
        recipients.setdefault(session.teacher_id, session.teacher)
    for user in recipients.values():
        notify(
            recipient=user,
            category=Notification.Category.ACADEMIQUE,
            level=Notification.Level.SUCCESS,
            title=title,
            message=message,
            target_type=TARGET_TYPE,
            target_id=str(publication.pk),
            payload={"publication_id": publication.pk, "semester_id": semester.pk},
            dedup_key=f"schedule-published-{publication.pk}",
        )
    events.audit(
        "publication_approved",
        actor=publication.decided_by,
        target=publication,
        after={"published": len(sessions), "notified": len(recipients)},
        reason=publication.decision_reason,
    )
    events.push_r13(
        "schedule.published",
        {
            "publication_id": publication.pk,
            "program": publication.program.code,
            "semester_id": semester.pk,
            "sessions": len(sessions),
        },
    )
