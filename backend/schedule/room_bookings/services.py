"""Reservation directe d'une salle par un enseignant (A2).

Regles metier :

* seul un enseignant (A2) — ou un superutilisateur — peut reserver ;
* la salle doit etre active et hors maintenance ;
* aucun chevauchement avec une seance (brouillon/publiee), un examen
  (brouillon/publie) ou une autre reservation confirmee de la meme salle ;
* l'enseignant ne peut pas se retrouver sur deux occupations en meme temps ;
* la reservation est confirmee immediatement (aucune validation N1) ;
* le departement (N1) recoit une notification d'information.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from authorization.models import UserRole
from authorization.services import has_any_role
from core.exceptions import ConflictError
from notifications.services import notify

from .. import events
from ..constants import BLOCKING_STATUSES, TEACHER
from ..models import ExamSession, Room, RoomBooking, ScheduleSession
from ..sessions.services import validate_room

NOTIFICATION_TITLE = "Nouvelle reservation de salle"


def _overlap(start, end):
    return Q(start_time__lt=end, end_time__gt=start)


def ensure_teacher(actor) -> None:
    if getattr(actor, "is_superuser", False):
        return
    if not has_any_role(actor, (TEACHER,)):
        raise PermissionDenied("Seul un enseignant (A2) peut reserver une salle.")


def _conflicts(*, room, teacher, day, start, end) -> list[dict]:
    conflicts: list[dict] = []

    sessions = (
        ScheduleSession.objects.filter(
            room=room, date=day, status__in=BLOCKING_STATUSES
        )
        .filter(_overlap(start, end))
        .select_related("module")
        .order_by("start_time")
    )
    for session in sessions:
        conflicts.append(
            {
                "type": "session",
                "id": session.pk,
                "label": session.module.name,
                "start_time": session.start_time.strftime("%H:%M"),
                "end_time": session.end_time.strftime("%H:%M"),
                "status": session.status,
            }
        )

    exams = (
        ExamSession.objects.filter(
            room=room, date=day, status__in=BLOCKING_STATUSES
        )
        .filter(_overlap(start, end))
        .select_related("module")
        .order_by("start_time")
    )
    for exam in exams:
        conflicts.append(
            {
                "type": "exam",
                "id": exam.pk,
                "label": exam.module.name,
                "start_time": exam.start_time.strftime("%H:%M"),
                "end_time": exam.end_time.strftime("%H:%M"),
                "status": exam.status,
            }
        )

    bookings = (
        RoomBooking.objects.filter(
            room=room, date=day, status=RoomBooking.Status.CONFIRMED
        )
        .filter(_overlap(start, end))
        .order_by("start_time")
    )
    for booking in bookings:
        conflicts.append(
            {
                "type": "booking",
                "id": booking.pk,
                "label": booking.course_label or f"Reservation #{booking.pk}",
                "start_time": booking.start_time.strftime("%H:%M"),
                "end_time": booking.end_time.strftime("%H:%M"),
                "status": booking.status,
            }
        )

    # Conflit d'emploi du temps de l'enseignant (hors salle demandee).
    teacher_sessions = (
        ScheduleSession.objects.filter(
            teacher=teacher, date=day, status__in=BLOCKING_STATUSES
        )
        .filter(_overlap(start, end))
        .select_related("module", "room")
        .order_by("start_time")
    )
    for session in teacher_sessions:
        conflicts.append(
            {
                "type": "teacher",
                "id": session.pk,
                "label": f"{session.module.name} ({session.room.code})",
                "start_time": session.start_time.strftime("%H:%M"),
                "end_time": session.end_time.strftime("%H:%M"),
                "status": session.status,
            }
        )
    teacher_bookings = (
        RoomBooking.objects.filter(teacher=teacher, date=day, status=RoomBooking.Status.CONFIRMED)
        .filter(_overlap(start, end))
        .select_related("room")
        .order_by("start_time")
    )
    for booking in teacher_bookings:
        conflicts.append(
            {
                "type": "teacher",
                "id": booking.pk,
                "label": f"Reservation {booking.room.code}",
                "start_time": booking.start_time.strftime("%H:%M"),
                "end_time": booking.end_time.strftime("%H:%M"),
                "status": booking.status,
            }
        )
    return conflicts


def _department_recipients(room: Room):
    """Comptes N1 du departement affectataire (ou de la faculte pour une salle commune)."""
    grants = UserRole.objects.filter(role__code="N1", is_active=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    )
    if room.department_id:
        grants = grants.filter(
            Q(department_id=room.department_id)
            | Q(department__faculty_id=room.department.faculty_id)
            | Q(faculty_id=room.department.faculty_id)
            | Q(department__isnull=True, faculty__isnull=True, program__isnull=True)
        )
    elif room.faculty_id:
        grants = grants.filter(
            Q(faculty_id=room.faculty_id)
            | Q(department__faculty_id=room.faculty_id)
            | Q(program__department__faculty_id=room.faculty_id)
            | Q(department__isnull=True, faculty__isnull=True, program__isnull=True)
        )
    else:
        grants = grants.filter(
            Q(department__isnull=True, faculty__isnull=True, program__isnull=True)
        )
    users = []
    seen = set()
    for grant in grants.select_related("user"):
        if grant.user_id in seen or not grant.user.is_active:
            continue
        seen.add(grant.user_id)
        users.append(grant.user)
    return users


def _notify_department(booking: RoomBooking, *, teacher_name: str, room: Room) -> None:
    label = booking.module.name if booking.module_id else booking.course_label or "Seance"
    message = (
        f"{teacher_name} a reserve la salle {room.code} - {room.name} "
        f"le {booking.date:%d/%m/%Y} de {booking.start_time:%H:%M} a "
        f"{booking.end_time:%H:%M}. Cours / seance : {label}."
    )
    for user in _department_recipients(room):
        notify(
            recipient=user,
            title=NOTIFICATION_TITLE,
            message=message,
            category="academique",
            target_type="schedule_room_booking",
            target_id=str(booking.pk),
            payload={
                "booking_id": booking.pk,
                "teacher": teacher_name,
                "room": room.code,
                "date": booking.date.isoformat(),
                "start_time": booking.start_time.strftime("%H:%M"),
                "end_time": booking.end_time.strftime("%H:%M"),
                "course": label,
            },
            dedup_key=f"room-booking-{booking.pk}-n1",
        )


def create_booking(*, actor, data: dict, request=None) -> RoomBooking:
    """Valide puis confirme immediatement la reservation ; notifie le departement."""
    ensure_teacher(actor)
    room = data["room"]
    day = data["date"]
    start = data["start_time"]
    end = data["end_time"]
    if end <= start:
        raise ValidationError({"end_time": ["L'heure de fin doit etre posterieure a l'heure de debut."]})

    module = data.get("module")
    if module is not None and not module.is_active:
        raise ValidationError({"module": ["Ce module est desactive."]})
    course_label = (data.get("course_label") or "").strip()[:150]
    if module is None and not course_label:
        raise ValidationError(
            {"course_label": ["Indiquez le cours ou la seance concernée par la reservation."]}
        )

    with transaction.atomic():
        # Serialise les reservations concurrentes de la meme salle.
        room = Room.objects.select_for_update().get(pk=room.pk)
        # Active, hors maintenance (leve 400/409 avec un message explicite).
        validate_room(room, [day])
        conflicts = _conflicts(room=room, teacher=actor, day=day, start=start, end=end)
        if conflicts:
            raise ConflictError(
                f"La salle {room.code} n'est pas disponible sur ce creneau : "
                f"{len(conflicts)} occupation(s) en conflit.",
                details={
                    "room": room.code,
                    "date": day.isoformat(),
                    "start_time": start.strftime("%H:%M"),
                    "end_time": end.strftime("%H:%M"),
                    "conflicts": conflicts,
                },
            )
        booking = RoomBooking.objects.create(
            room=room,
            teacher=actor,
            module=module,
            course_label=course_label,
            date=day,
            start_time=start,
            end_time=end,
            status=RoomBooking.Status.CONFIRMED,
            created_by=actor,
        )
        events.audit(
            "room_booked",
            actor=actor,
            target=booking,
            after={
                "room": room.code,
                "date": booking.date.isoformat(),
                "start_time": booking.start_time.strftime("%H:%M"),
                "end_time": booking.end_time.strftime("%H:%M"),
                "course": booking.course_label,
                "module_id": booking.module_id,
            },
            request=request,
        )

    teacher_name = str(getattr(actor, "nom_complet", "") or actor.matricule or actor)
    _notify_department(booking, teacher_name=teacher_name, room=room)
    return booking
