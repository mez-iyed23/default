"""Disponibilite des salles sur un creneau.

Une salle est disponible si elle est active et qu'aucune seance en brouillon
ou publiee ne l'occupe sur un creneau qui chevauche la demande. Les seances
annulees, refusees ou en attente de rattrapage ne bloquent pas la salle.
"""
from __future__ import annotations

from rest_framework.exceptions import ValidationError

from ..conflict_detection.services import find_conflicts
from ..models import Room


def validate_request(day, start, end) -> None:
    if day is None or start is None or end is None:
        raise ValidationError({"date": ["La date, l'heure de debut et l'heure de fin sont obligatoires."]})
    if end <= start:
        raise ValidationError({"end_time": ["L'heure de fin doit etre posterieure a l'heure de debut."]})


def room_status(room: Room, *, day, start, end, exclude_ids=()) -> dict:
    conflicts = [] if not room.is_active else find_conflicts(
        day=day, start=start, end=end, room_id=room.pk, exclude_ids=exclude_ids
    )
    return {
        "room": {
            "id": room.pk,
            "code": room.code,
            "name": room.name,
            "building": room.building,
            "capacity": room.capacity,
            "kind": room.kind,
        },
        "available": room.is_active and not conflicts,
        "reason": "" if room.is_active else "Salle desactivee.",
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
