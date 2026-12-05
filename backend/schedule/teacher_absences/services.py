"""CDC M3 : absences des enseignants.

* l'enseignant declare une absence avant sa seance ; N1 est previent immediat ;
* une absence est **presumee** (RG-14) si la feuille de presence P3 n'est pas
  ouverte 15 minutes apres le debut de la seance ;
* l'enseignant peut regulariser un oubli d'ouverture ;
* N1 confirme (la seance est annulee, donc visible des etudiants) ou leve
  l'absence ; chaque decision est journalisee et notifiee.

La detection est appelee par la commande ``detect_presumed_absences`` (tache
planifiee) et rafraichie a la lecture du tableau de bord N1 : aucune absence
presumee n'est inventee, elle est deduite des seances et des feuilles P3.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from django.apps import apps
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.exceptions import ConflictError, PermissionDeniedError

from .. import events
from ..constants import (
    ADMIN_ROLES,
    OPEN_ABSENCE_STATUSES,
    PRESUMED_ABSENCE_DELAY_MINUTES,
    TEACHER,
    AbsenceKind,
    AbsenceStatus,
    SessionStatus,
)
from ..models import ScheduleSession, TeacherAbsence
from ..permissions import ensure_program_admin, has_program_role, has_role
from ..sessions.services import cancel_session


def _attendance_opened(session_id: int) -> bool:
    if not apps.is_installed("attendance"):
        return False
    sheet = apps.get_model("attendance", "AttendanceSession")
    return sheet.objects.filter(timetable_session_id=session_id).exists()


def _start_at(session: ScheduleSession) -> datetime:
    naive = datetime.combine(session.date, session.start_time)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _ensure_owner_or_admin(actor, session: ScheduleSession) -> None:
    if session.teacher_id == actor.pk and has_role(actor, (TEACHER,)):
        return
    ensure_program_admin(actor, session.program)


def _notify_admins(absence: TeacherAbsence, *, title: str, message: str, dedup: str) -> int:
    return events.notify_program_admins(
        absence.session.program,
        title=title,
        message=message,
        dedup=dedup,
        target=absence,
    )


def declare_absence(*, actor, session: ScheduleSession, reason: str, request=None) -> TeacherAbsence:
    """L'enseignant (ou N1) declare une absence avant la seance."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": ["Le motif de l'absence est obligatoire."]})
    with transaction.atomic():
        session = ScheduleSession.objects.select_for_update().select_related(
            "program__department__faculty", "teacher", "room", "module"
        ).get(pk=session.pk)
        _ensure_owner_or_admin(actor, session)
        if session.status not in (SessionStatus.DRAFT, SessionStatus.PUBLISHED):
            raise ConflictError("Seule une seance planifiee peut faire l'objet d'une absence.")
        if _start_at(session) <= timezone.now():
            raise ConflictError("Une absence se declare avant le debut de la seance.")
        if TeacherAbsence.objects.filter(session=session, status__in=OPEN_ABSENCE_STATUSES).exists():
            raise ConflictError("Une absence est deja enregistree pour cette seance.")
        try:
            with transaction.atomic():
                absence = TeacherAbsence.objects.create(
                    session=session,
                    teacher=session.teacher,
                    kind=AbsenceKind.DECLARED,
                    status=AbsenceStatus.DECLARED,
                    reason=reason[:255],
                )
        except IntegrityError:
            raise ConflictError("Une absence est deja enregistree pour cette seance.") from None
        events.audit(
            "teacher_absence_declared",
            actor=actor,
            target=absence,
            after={"session_id": session.pk, "kind": absence.kind, "reason": absence.reason},
            request=request,
        )
        _notify_admins(
            absence,
            title="Absence enseignant declaree",
            message=f"{session.teacher.nom_complet or session.teacher.matricule} declare une absence : "
            f"{events.describe_session(session)}. Motif : {reason}",
            dedup=f"absence-declared-{absence.pk}",
        )
    return absence


def detect_presumed_absences(*, now=None, request=None) -> list[TeacherAbsence]:
    """RG-14 : presence non ouverte 15 minutes apres le debut => absence presumee."""
    now = now or timezone.now()
    delay = timedelta(minutes=PRESUMED_ABSENCE_DELAY_MINUTES)
    today = timezone.localdate(now)
    candidates = (
        ScheduleSession.objects.filter(
            status=SessionStatus.PUBLISHED,
            date__gte=today - timedelta(days=1),
            date__lte=today,
        )
        .select_related("program__department__faculty", "teacher", "room", "module")
        .order_by("date", "start_time")[:500]
    )
    created = []
    for session in candidates:
        start = _start_at(session)
        if start + delay > now or start + delay < now - timedelta(hours=12):
            continue
        if _attendance_opened(session.pk):
            continue
        if TeacherAbsence.objects.filter(session=session).exists():
            continue
        with transaction.atomic():
            try:
                with transaction.atomic():
                    absence = TeacherAbsence.objects.create(
                        session=session,
                        teacher=session.teacher,
                        kind=AbsenceKind.PRESUMED,
                        status=AbsenceStatus.PRESUMED,
                        reason="Feuille de presence non ouverte 15 minutes apres le debut de la seance.",
                        detected_at=now,
                    )
            except IntegrityError:
                continue
            events.audit(
                "teacher_absence_presumed",
                actor=None,
                target=absence,
                after={"session_id": session.pk, "detected_at": now.isoformat()},
                request=request,
            )
            _notify_admins(
                absence,
                title="Absence enseignant presumee",
                message=f"Presence non ouverte pour {events.describe_session(session)} "
                f"(enseignant {session.teacher.nom_complet or session.teacher.matricule}).",
                dedup=f"absence-presumed-{absence.pk}",
            )
        created.append(absence)
    return created


def regularize_absence(*, actor, absence: TeacherAbsence, reason: str, request=None) -> TeacherAbsence:
    """L'enseignant regularise un oubli d'ouverture de la presence."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": ["Le motif de la regularisation est obligatoire."]})
    with transaction.atomic():
        absence = TeacherAbsence.objects.select_for_update().select_related(
            "session__program__department__faculty", "session__teacher", "session__room", "session__module"
        ).get(pk=absence.pk)
        if absence.teacher_id != actor.pk:
            raise PermissionDeniedError("Seul l'enseignant concerne peut regulariser son absence.")
        if absence.status not in (AbsenceStatus.PRESUMED, AbsenceStatus.DECLARED):
            raise ConflictError("Cette absence a deja ete traitee par N1.")
        absence.status = AbsenceStatus.REGULARIZED
        absence.regularized_at = timezone.now()
        absence.reason = reason[:255]
        absence.save()
        events.audit(
            "teacher_absence_regularized",
            actor=actor,
            target=absence,
            after={"status": absence.status, "reason": absence.reason},
            request=request,
        )
        _notify_admins(
            absence,
            title="Absence enseignant regularisee",
            message=f"{absence.teacher.nom_complet or absence.teacher.matricule} a regularise son absence : "
            f"{events.describe_session(absence.session)}. Motif : {reason}",
            dedup=f"absence-regularized-{absence.pk}",
        )
    return absence


def decide_absence(*, actor, absence: TeacherAbsence, confirm: bool, reason: str = "", request=None) -> TeacherAbsence:
    """N1 confirme (annule la seance) ou leve l'absence presumee/declaree."""
    if not confirm and not (reason or "").strip():
        raise ValidationError({"reason": ["Un motif est obligatoire pour lever une absence."]})
    with transaction.atomic():
        absence = TeacherAbsence.objects.select_for_update().select_related(
            "session__program__department__faculty", "session__teacher", "session__room", "session__module"
        ).get(pk=absence.pk)
        ensure_program_admin(actor, absence.session.program, ADMIN_ROLES)
        if absence.status not in OPEN_ABSENCE_STATUSES:
            raise ConflictError("Cette absence a deja ete decidee.")
        before = absence.status
        absence.decided_by = actor
        absence.decided_at = timezone.now()
        absence.decision_reason = (reason or "").strip()[:255]
        absence.status = AbsenceStatus.CONFIRMED if confirm else AbsenceStatus.CLEARED
        absence.save()
        if confirm and absence.session.status == SessionStatus.PUBLISHED:
            cancel_session(
                actor=actor,
                session=absence.session,
                reason=absence.decision_reason or f"Absence de l'enseignant ({absence.get_kind_display()}).",
                request=request,
            )
        events.audit(
            "teacher_absence_confirmed" if confirm else "teacher_absence_cleared",
            actor=actor,
            target=absence,
            before={"status": before},
            after={"status": absence.status, "session_status": absence.session.status},
            reason=absence.decision_reason,
            request=request,
        )
        events.notify_session_audience(
            absence.session,
            title="Absence enseignant confirmee" if confirm else "Absence enseignant levee",
            message=(
                f"Absence confirmee : {events.describe_session(absence.session)}."
                if confirm
                else f"Absence levee : {events.describe_session(absence.session)} est maintenue."
            ),
            dedup=f"absence-decided-{absence.pk}",
            level="warning",
        )
    return absence


def visible_absences(user):
    """Absences du perimetre : les siennes (A2) ou celles de ses parcours (N1/N2/N3)."""
    from ..permissions import admin_program_ids, is_superuser

    queryset = TeacherAbsence.objects.select_related(
        "session__module", "session__program", "session__room", "teacher", "decided_by"
    )
    if is_superuser(user):
        return queryset
    scope = admin_program_ids(user)
    condition = None
    if scope is None:
        return queryset
    if scope:
        condition = queryset.filter(session__program_id__in=scope)
    if has_role(user, (TEACHER,)):
        own = queryset.filter(teacher=user)
        return own if condition is None else (condition | own)
    return condition if condition is not None else queryset.none()


def dashboard(*, user, refresh: bool = True) -> dict:
    """CDC M3 / TB-02 : absences enseignants et seances concernees."""
    if refresh and has_role(user, ADMIN_ROLES):
        detect_presumed_absences()
    queryset = visible_absences(user).order_by("-created_at", "-pk")
    rows = list(queryset[:200])
    counts = {status: 0 for status in AbsenceStatus.values}
    for row in queryset:
        counts[row.status] = counts.get(row.status, 0) + 1
    return {
        "counts": counts,
        "open_count": sum(counts[status] for status in OPEN_ABSENCE_STATUSES),
        "results": rows,
    }