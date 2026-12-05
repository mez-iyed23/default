"""Disponibilite et etat des salles.

Une salle est disponible si elle est active, hors maintenance ce jour-la, et
qu'aucune seance en brouillon ou publiee ne l'occupe sur un creneau qui
chevauche la demande. Les seances annulees, refusees ou en attente de
rattrapage ne bloquent pas la salle (une demande de rattrapage est revérifiee
a sa validation).

Concurrence : ``update_room`` verrouille la ligne de la salle avant de verifier
les seances a venir ; toute reservation (``sessions.services.validate_room``)
prend le meme verrou. Une mise en maintenance et une reservation concurrentes
sont donc serialisees : l'une des deux est refusee (409), jamais les deux
acceptees.
"""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.exceptions import ConflictError

from ..constants import BLOCKING_STATUSES
from ..conflict_detection.services import find_conflicts
from ..models import Room, RoomBooking, ScheduleSession

#: Champs dont la modification peut rendre une salle indisponible.
_RESTRICTING_FIELDS = ("is_active", "maintenance_start", "maintenance_end")


def validate_request(day, start, end) -> None:
    if day is None or start is None or end is None:
        raise ValidationError({"date": ["La date, l'heure de debut et l'heure de fin sont obligatoires."]})
    if end <= start:
        raise ValidationError({"end_time": ["L'heure de fin doit etre posterieure a l'heure de debut."]})


def _unavailability_reason(room: Room, day) -> str:
    if not room.is_active:
        return "Salle desactivee."
    if room.under_maintenance(day):
        detail = f" : {room.maintenance_reason}" if room.maintenance_reason else ""
        return f"Salle en maintenance{detail}."
    return ""


def _booking_conflicts(room: Room, *, day, start, end) -> list[dict]:
    """Reservations confirmees qui occupent la salle sur le creneau."""
    bookings = RoomBooking.objects.filter(
        room=room, date=day, status=RoomBooking.Status.CONFIRMED,
        start_time__lt=end, end_time__gt=start,
    ).order_by("start_time")
    return [
        {
            "types": ["booking"],
            "booking_id": booking.pk,
            "date": booking.date.isoformat(),
            "start_time": booking.start_time.strftime("%H:%M"),
            "end_time": booking.end_time.strftime("%H:%M"),
            "label": booking.course_label or f"Reservation #{booking.pk}",
        }
        for booking in bookings
    ]


def room_status(room: Room, *, day, start, end, exclude_ids=()) -> dict:
    reason = _unavailability_reason(room, day)
    conflicts = [] if reason else find_conflicts(
        day=day, start=start, end=end, room_id=room.pk, exclude_ids=exclude_ids
    )
    if not reason:
        conflicts = [*conflicts, *_booking_conflicts(room, day=day, start=start, end=end)]
    return {
        "room": {
            "id": room.pk,
            "code": room.code,
            "name": room.name,
            "building": room.building,
            "capacity": room.capacity,
            "kind": room.kind,
        },
        "available": not reason and not conflicts,
        "reason": reason,
        "conflicts": conflicts,
    }


def availability(*, day, start, end, room=None, min_capacity=None, kind=None, exclude_ids=()) -> dict:
    validate_request(day, start, end)
    if room is not None:
        rooms = [room]
    else:
        queryset = Room.objects.filter(is_active=True)
        if min_capacity:
            queryset = queryset.filter(capacity__gte=min_capacity)
        if kind:
            queryset = queryset.filter(kind=kind)
        rooms = list(queryset.order_by("code"))
    results = [room_status(item, day=day, start=start, end=end, exclude_ids=exclude_ids) for item in rooms]
    return {
        "date": day.isoformat(),
        "start_time": start.strftime("%H:%M"),
        "end_time": end.strftime("%H:%M"),
        "available_count": sum(1 for item in results if item["available"]),
        "results": results,
    }


def _blocking_sessions(room: Room, *, start, end=None):
    """Seances a venir (brouillon ou publiees) dans la salle entre ``start`` et ``end``."""
    queryset = ScheduleSession.objects.filter(
        room=room, status__in=BLOCKING_STATUSES, date__gte=max(start, timezone.localdate())
    )
    if end is not None:
        queryset = queryset.filter(date__lte=end)
    return queryset.order_by("date", "start_time")


def _blocking_bookings(room: Room, *, start, end=None):
    queryset = RoomBooking.objects.filter(
        room=room,
        status=RoomBooking.Status.CONFIRMED,
        date__gte=max(start, timezone.localdate()),
    )
    if end is not None:
        queryset = queryset.filter(date__lte=end)
    return queryset.order_by("date", "start_time")


def update_room(*, actor, room: Room, data: dict, request=None) -> Room:
    """Modifie une salle ; refuse (409) de la desactiver ou de la mettre en
    maintenance tant que des seances a venir l'occupent sur la periode."""
    with transaction.atomic():
        room = Room.objects.select_for_update().get(pk=room.pk)
        before = {field: getattr(room, field) for field in _RESTRICTING_FIELDS}
        for field, value in data.items():
            setattr(room, field, value)
        if not room.is_active and before["is_active"]:
            blocking = _blocking_sessions(room, start=timezone.localdate())
            reason = "desactiver"
        elif room.maintenance_start and (
            room.maintenance_start != before["maintenance_start"]
            or room.maintenance_end != before["maintenance_end"]
        ):
            blocking = _blocking_sessions(room, start=room.maintenance_start, end=room.maintenance_end)
            reason = "mettre en maintenance sur cette periode"
        else:
            blocking = ScheduleSession.objects.none()
            reason = ""
        sessions = list(blocking.values("id", "date", "start_time", "end_time", "status")[:50])
        if reason:
            for booking in _blocking_bookings(
                room,
                start=room.maintenance_start or timezone.localdate(),
                end=room.maintenance_end,
            )[:50]:
                sessions.append(
                    {
                        "id": booking.pk,
                        "date": booking.date,
                        "start_time": booking.start_time,
                        "end_time": booking.end_time,
                        "status": "BOOKING",
                    }
                )
        if sessions:
            raise ConflictError(
                f"Impossible de {reason} la salle {room.code} : {len(sessions)} seance(s) a venir "
                "l'occupent encore. Deplacez-les ou annulez-les d'abord.",
                details={
                    "room": room.code,
                    "sessions": [
                        {
                            "id": item["id"],
                            "date": item["date"].isoformat(),
                            "start_time": item["start_time"].strftime("%H:%M"),
                            "end_time": item["end_time"].strftime("%H:%M"),
                            "status": item["status"],
                        }
                        for item in sessions
                    ],
                },
            )
        room.save()
    return room
