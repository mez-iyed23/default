"""Seances : creation (unitaire ou hebdomadaire), modification, suppression, annulation.

Regles :

* le parcours, le semestre, l'annee et le niveau sont deduits du module (P1) ;
* l'enseignant doit etre affecte au module pour l'annee (``TeachingAssignment``) ;
* la date doit tomber dans le semestre (ou, a defaut, dans l'annee academique) ;
* aucun conflit enseignant / salle / groupe (409), verifie sous verrou ;
* la salle doit etre active et hors maintenance a chaque date (409) ; sa ligne
  est verrouillee pendant la reservation pour qu'une mise en maintenance
  concurrente ne laisse passer aucune seance ;
* un brouillon se modifie ou se supprime librement (N1/N2/N3 de la portee),
  sauf pendant sa validation ;
* une seance publiee est verrouillee : seule une correction N2/N3 motivee la
  modifie, et l'annulation (N1/N2/N3) exige un motif ; chaque changement est
  journalise (audit P1) et notifie aux personnes concernees.
"""
from __future__ import annotations

import uuid
from datetime import timedelta

from django.apps import apps
from django.db import transaction
from django.utils import timezone

from academic_structure.models import StudentEnrollment, TeachingAssignment
from rest_framework.exceptions import ValidationError

from core.exceptions import ConflictError, PermissionDeniedError

from .. import events
from ..calendar.services import overlaps_break, split_series, validate_day
from ..conflict_detection.services import find_conflicts, lock_slots, raise_if_conflicts
from ..constants import (
    ADMIN_ROLES,
    ALLOWED_ROOM_KINDS,
    CORRECTION_ROLES,
    MAX_SERIES_WEEKS,
    PublicationStatus,
    RoomKind,
    SessionStatus,
)
from ..models import Room, ScheduleSession, TimetablePublication
from ..permissions import ensure_program_admin, has_program_role

EDITABLE_FIELDS = (
    "module",
    "teacher",
    "room",
    "session_type",
    "date",
    "start_time",
    "end_time",
    "group_label",
    "notes",
)
#: Champs qui font partie de l'identite d'une feuille de presence P3 deja
#: ouverte (module, date, creneau, sous-groupe) ou de son proprietaire.
PLACEMENT_FIELDS = ("module", "teacher", "date", "start_time", "end_time", "group_label")


# --------------------------------------------------------------------------- validation
def module_context(module) -> dict:
    """Parcours, semestre, annee et niveau deduits du module P1."""
    if not module.is_active:
        raise ValidationError({"module": ["Ce module est desactive."]})
    unit = module.teaching_unit
    semester = unit.semester
    return {
        "program": unit.program,
        "semester": semester,
        "academic_year": semester.academic_year,
        # Semestres 1-2 = niveau 1, 3-4 = niveau 2, ... (convention P1/P3).
        "level": (semester.number + 1) // 2,
    }


def validate_period(day, start, end, semester) -> None:
    if start is None or end is None or day is None:
        raise ValidationError({"date": ["La date, l'heure de debut et l'heure de fin sont obligatoires."]})
    if end <= start:
        raise ValidationError({"end_time": ["L'heure de fin doit etre posterieure a l'heure de debut."]})
    department_id = semester.program.department_id
    academic_year_id = semester.academic_year_id
    if overlaps_break(start, end, department_id, academic_year_id):
        from ..department_settings.services import effective_break

        break_start, break_end = effective_break(department_id, academic_year_id)
        raise ValidationError(
            {"start_time": [f"Le creneau chevauche la pause dejeuner ({break_start}-{break_end})."]}
        )
    first = semester.start_date or semester.academic_year.start_date
    last = semester.end_date or semester.academic_year.end_date
    if (first and day < first) or (last and day > last):
        raise ValidationError(
            {
                "date": [
                    f"La date doit etre comprise dans la periode du semestre ({first:%d/%m/%Y} - {last:%d/%m/%Y})."
                ]
            }
        )


def validate_teacher(teacher, module, academic_year) -> None:
    if not teacher.is_active:
        raise ValidationError({"teacher": ["Ce compte enseignant est desactive."]})
    if not TeachingAssignment.objects.filter(
        teacher=teacher, module=module, academic_year=academic_year
    ).exists():
        raise ValidationError(
            {"teacher": ["Cet enseignant n'est pas affecte a ce module pour cette annee academique."]}
        )


def expected_headcount(program, level, academic_year, group_label: str = "") -> int | None:
    """Effectif attendu : promotion entiere pour un CM, inconnu pour un sous-groupe.

    Les sous-groupes (G1, TP2...) ne sont pas des inscriptions P1 : sans
    effectif fiable, la capacite n'est pas controlee pour eux (RG-07).
    """
    if group_label:
        return None
    return StudentEnrollment.objects.filter(
        program=program,
        level=level,
        academic_year=academic_year,
        status=StudentEnrollment.Status.ACTIVE,
    ).count()


def validate_room(room, days=(), *, program=None, session_type: str = "", headcount=None) -> Room:
    """Salle active, hors maintenance, affectee au departement, de type et de
    capacite compatibles (RG-05, RG-07).

    Dans une transaction, la ligne de la salle est relue sous verrou
    (``SELECT ... FOR UPDATE``) : une desactivation ou une mise en maintenance
    concurrente (``schedule.rooms``) attend la fin de la reservation, puis voit
    la seance creee et la refuse. Renvoie la salle relue.
    """
    if transaction.get_connection().in_atomic_block:
        room = Room.objects.select_for_update().get(pk=room.pk)
    if not room.is_active:
        raise ValidationError({"room": ["Cette salle est desactivee."]})
    if program is not None and not room.allows_department(program.department_id):
        raise ValidationError(
            {
                "room": [
                    f"La salle {room.code} est affectee au departement {room.department.code} : "
                    "elle n'est pas utilisable par ce parcours (RG-05)."
                ]
            }
        )
    allowed = ALLOWED_ROOM_KINDS.get(session_type)
    if allowed and room.kind not in allowed:
        labels = ", ".join(str(RoomKind(kind).label) for kind in allowed)
        raise ValidationError(
            {
                "room": [
                    f"Une seance {session_type} exige une salle de type : {labels} "
                    f"(la salle {room.code} est de type {room.get_kind_display()})."
                ]
            }
        )
    if headcount is not None and headcount > room.capacity:
        raise ValidationError(
            {
                "room": [
                    f"La salle {room.code} a {room.capacity} places pour {headcount} etudiants inscrits : "
                    "capacite insuffisante (RG-07)."
                ]
            }
        )
    blocked = sorted({day for day in days if day is not None and room.under_maintenance(day)})
    if blocked:
        until = f" jusqu'au {room.maintenance_end:%d/%m/%Y}" if room.maintenance_end else ""
        reason = f" ({room.maintenance_reason})" if room.maintenance_reason else ""
        raise ConflictError(
            f"La salle {room.code} est en maintenance{until}{reason} : reservation refusee.",
            details={
                "room": room.code,
                "maintenance": {
                    "start": room.maintenance_start.isoformat(),
                    "end": room.maintenance_end.isoformat() if room.maintenance_end else None,
                    "reason": room.maintenance_reason,
                },
                "dates": [day.isoformat() for day in blocked],
            },
        )
    return room


def slot_of(session_like: dict) -> dict:
    return {
        "day": session_like["date"],
        "teacher_id": session_like["teacher"].pk,
        "room_id": session_like["room"].pk,
        "program_id": session_like["program"].pk,
        "level": session_like["level"],
        "academic_year_id": session_like["academic_year"].pk,
    }


def conflicts_for(data: dict, *, exclude_ids=()) -> list[dict]:
    return find_conflicts(
        day=data["date"],
        start=data["start_time"],
        end=data["end_time"],
        teacher_id=data["teacher"].pk,
        room_id=data["room"].pk,
        program_id=data["program"].pk,
        level=data["level"],
        academic_year_id=data["academic_year"].pk,
        group_label=data.get("group_label", ""),
        exclude_ids=exclude_ids,
    )


def attendance_sheet_exists(session: ScheduleSession) -> bool:
    """Vrai si P3 a deja ouvert une feuille de presence pour cette seance.

    Lecture seule et optionnelle : M1 ne depend pas de P3 a l'import.
    """
    if not apps.is_installed("attendance"):
        return False
    sheet_model = apps.get_model("attendance", "AttendanceSession")
    return sheet_model.objects.filter(timetable_session_id=session.pk).exists()


def pending_publication_for(session: ScheduleSession) -> TimetablePublication | None:
    publication = TimetablePublication.objects.filter(
        semester_id=session.semester_id, status=PublicationStatus.PENDING
    ).first()
    if publication and session.pk in (publication.session_ids or []):
        return publication
    return None


def _lock(session: ScheduleSession) -> ScheduleSession:
    return (
        ScheduleSession.objects.select_for_update(of=("self",))
        .select_related(
            "module__teaching_unit__semester__academic_year",
            "program__department__faculty",
            "teacher",
            "room",
        )
        .get(pk=session.pk)
    )


# --------------------------------------------------------------------------- creation
def create_sessions(*, actor, data: dict, request=None) -> list[ScheduleSession]:
    """Cree une seance (brouillon) ou une serie hebdomadaire jusqu'a ``repeat_until``."""
    module = data["module"]
    context = module_context(module)
    ensure_program_admin(actor, context["program"])
    validate_teacher(data["teacher"], module, context["academic_year"])

    base = {**data, **context}
    base.pop("repeat_until", None)
    days = [data["date"]]
    repeat_until = data.get("repeat_until")
    if repeat_until:
        if repeat_until < data["date"]:
            raise ValidationError({"repeat_until": ["La fin de serie doit suivre la premiere date."]})
        day = data["date"] + timedelta(weeks=1)
        while day <= repeat_until:
            days.append(day)
            day += timedelta(weeks=1)
        if len(days) > MAX_SERIES_WEEKS:
            raise ValidationError(
                {"repeat_until": [f"Une serie est limitee a {MAX_SERIES_WEEKS} semaines."]}
            )
    skipped_days: list = []
    if len(days) > 1:
        # CDC M1 : une serie saute les week-ends et les periodes bloquantes.
        days, skipped_days = split_series(days, context["academic_year"])
        if not days:
            raise ValidationError(
                {"date": ["Toutes les dates de la serie sont bloquees par le calendrier academique."]}
            )
    else:
        validate_day(days[0], context["academic_year"])
    for day in days:
        validate_period(day, data["start_time"], data["end_time"], context["semester"])

    series_id = uuid.uuid4() if len(days) > 1 else None
    with transaction.atomic():
        validate_room(
            data["room"],
            days,  # serie : tout ou rien
            program=context["program"],
            session_type=data["session_type"],
            headcount=expected_headcount(
                context["program"], context["level"], context["academic_year"], data.get("group_label", "")
            ),
        )
        occurrences = [{**base, "date": day} for day in days]
        lock_slots(slot_of(item) for item in occurrences)
        conflicts = []
        for item in occurrences:
            conflicts.extend(conflicts_for(item))
        raise_if_conflicts(conflicts)
        created = [
            ScheduleSession.objects.create(
                **item,
                series_id=series_id,
                status=SessionStatus.DRAFT,
                created_by=actor,
                updated_by=actor,
            )
            for item in occurrences
        ]
        for session in created:
            events.audit(
                "session_created",
                actor=actor,
                target=session,
                after=events.session_snapshot(session),
                request=request,
                series_id=str(series_id) if series_id else "",
                skipped_dates=[day.isoformat() for day in skipped_days],
            )
    return created


# --------------------------------------------------------------------------- modification
def update_session(*, actor, session: ScheduleSession, data: dict, reason: str = "", request=None) -> ScheduleSession:
    """Modifie une seance (brouillon) ou corrige une seance publiee (N2/N3, motif)."""
    with transaction.atomic():
        session = _lock(session)
        published = session.status == SessionStatus.PUBLISHED
        if session.status not in (SessionStatus.DRAFT, SessionStatus.PUBLISHED):
            raise ConflictError(
                f"Une seance au statut « {session.get_status_display()} » ne peut pas etre modifiee."
            )
        if published:
            if not has_program_role(actor, CORRECTION_ROLES, session.program):
                raise PermissionDeniedError(
                    "Emploi du temps publie et verrouille : seule une correction N2/N3 est possible."
                )
            if not (reason or "").strip():
                raise ValidationError({"change_reason": ["Le motif de la correction est obligatoire."]})
        else:
            ensure_program_admin(actor, session.program)
            if pending_publication_for(session):
                raise ConflictError("Cette seance est en cours de validation pour publication.")

        before = events.session_snapshot(session)
        old_teacher = session.teacher
        values = {field: getattr(session, field) for field in EDITABLE_FIELDS}
        values.update({key: value for key, value in data.items() if key in EDITABLE_FIELDS})

        context = module_context(values["module"])
        if context["program"].pk != session.program_id:
            # Changer de parcours reviendrait a creer une autre seance.
            ensure_program_admin(actor, context["program"])
        validate_teacher(values["teacher"], values["module"], context["academic_year"])
        validate_period(values["date"], values["start_time"], values["end_time"], context["semester"])
        validate_day(values["date"], context["academic_year"])
        if (
            values["room"].pk != session.room_id
            or values["date"] != session.date
            or values["session_type"] != session.session_type
            or values["group_label"] != session.group_label
        ):
            validate_room(
                values["room"],
                [values["date"]],
                program=context["program"],
                session_type=values["session_type"],
                headcount=expected_headcount(
                    context["program"], context["level"], context["academic_year"], values["group_label"]
                ),
            )

        moved = any(getattr(session, field) != values[field] for field in PLACEMENT_FIELDS)
        if moved and attendance_sheet_exists(session):
            raise ConflictError(
                "Une feuille de presence existe deja pour cette seance : seule la salle ou la "
                "remarque peut encore etre corrigee."
            )

        candidate = {**values, **context}
        lock_slots([slot_of(candidate)])
        raise_if_conflicts(conflicts_for(candidate, exclude_ids=[session.pk]))

        for field, value in {**values, **context}.items():
            setattr(session, field, value)
        session.revision += 1
        session.updated_by = actor
        session.save()
        after = events.session_snapshot(session)
        events.audit(
            "session_corrected" if published else "session_updated",
            actor=actor,
            target=session,
            before=before,
            after=after,
            reason=reason,
            request=request,
        )
        if published and before != after:
            events.notify_session_audience(
                session,
                title="Seance modifiee",
                message=f"Modification de l'emploi du temps : {events.describe_session(session)}. Motif : {reason}",
                dedup=f"changed-{session.pk}-{session.revision}",
                extra_recipients=[old_teacher] if old_teacher.pk != session.teacher_id else (),
            )
            events.push_r13(
                "schedule.session.updated",
                {"session_id": session.pk, "before": before, "after": after, "reason": reason},
            )
    return session


def delete_session(*, actor, session: ScheduleSession, request=None) -> None:
    """Supprime un brouillon (jamais une seance publiee : elle s'annule)."""
    with transaction.atomic():
        session = _lock(session)
        ensure_program_admin(actor, session.program)
        if session.status != SessionStatus.DRAFT:
            raise ConflictError(
                "Seule une seance en brouillon peut etre supprimee ; une seance publiee doit etre annulee."
            )
        if pending_publication_for(session):
            raise ConflictError("Cette seance est en cours de validation pour publication.")
        events.audit(
            "session_deleted", actor=actor, target=session, before=events.session_snapshot(session), request=request
        )
        session.delete()


def cancel_session(*, actor, session: ScheduleSession, reason: str, request=None) -> ScheduleSession:
    """Annule une seance publiee (motif obligatoire) et previent les personnes concernees."""
    if not (reason or "").strip():
        raise ValidationError({"reason": ["Le motif d'annulation est obligatoire."]})
    with transaction.atomic():
        session = _lock(session)
        ensure_program_admin(actor, session.program, ADMIN_ROLES)
        if session.status == SessionStatus.DRAFT:
            raise ConflictError("Un brouillon se supprime ; seule une seance publiee s'annule.")
        if session.status != SessionStatus.PUBLISHED:
            raise ConflictError(
                f"Une seance au statut « {session.get_status_display()} » ne peut pas etre annulee."
            )
        if attendance_sheet_exists(session):
            raise ConflictError("Une feuille de presence a deja ete ouverte pour cette seance.")
        before = events.session_snapshot(session)
        session.status = SessionStatus.CANCELLED
        session.cancelled_at = timezone.now()
        session.cancellation_reason = reason.strip()[:255]
        session.updated_by = actor
        session.revision += 1
        session.save()
        events.audit(
            "session_cancelled",
            actor=actor,
            target=session,
            before=before,
            after=events.session_snapshot(session),
            reason=reason,
            request=request,
        )
        events.notify_session_audience(
            session,
            title="Seance annulee",
            message=f"Seance annulee : {events.describe_session(session)}. Motif : {reason}",
            dedup=f"cancelled-{session.pk}",
            level="warning",
        )
        events.push_r13("schedule.session.cancelled", {"session_id": session.pk, "reason": reason})
    return session
