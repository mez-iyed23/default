"""Append-only audit log and in-app notification helpers."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from .models import AuditLog, Notification


def log(
    db: Session,
    *,
    actor_id: int | None,
    action: str,
    target: str = "",
    details: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        target=target[:255],
        details=json.dumps(details or {}, ensure_ascii=False),
    )
    db.add(entry)
    return entry


def notify(db: Session, *, user_id: int, title: str, body: str = "") -> Notification:
    item = Notification(user_id=user_id, title=title[:255], body=body)
    db.add(item)
    return item
