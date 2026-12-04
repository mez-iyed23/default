"""Passerelle vers le service de notifications du socle P1.

Aucun modele de notification n'est cree ici : tout passe par
``notifications.services.notify`` (categorie ``academique``).
"""
from __future__ import annotations

from typing import Any, Iterable

from notifications.services import notify as p1_notify

CATEGORY = "academique"
TARGET_TYPE = "attendance"


def notify(
    user: Any,
    title: str,
    body: str,
    *,
    data: dict | None = None,
    level: str = "info",
    target_id: Any = "",
    dedup_key: str = "",
) -> str:
    """Cree une notification P1 et retourne sa reference (identifiant)."""
    if user is None or not getattr(user, "pk", None):
        return ""
    notification, _created = p1_notify(
        recipient=user,
        title=title,
        message=body,
        category=CATEGORY,
        level=level,
        target_type=TARGET_TYPE,
        target_id=str(target_id or ""),
        payload=data or {},
        dedup_key=dedup_key,
    )
    return str(notification.pk)


def notify_many(
    users: Iterable[Any],
    title: str,
    body: str,
    *,
    data: dict | None = None,
    level: str = "info",
    target_id: Any = "",
) -> list[str]:
    """Notifie plusieurs destinataires (sans doublon)."""
    references: list[str] = []
    seen: set[int] = set()
    for user in users:
        key = getattr(user, "pk", None)
        if key is None or key in seen:
            continue
        seen.add(key)
        reference = notify(user, title, body, data=data, level=level, target_id=target_id)
        if reference:
            references.append(reference)
    return references
