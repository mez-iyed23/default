"""R13 simulé : réception d'événements en provenance de R2 Pédagogie.

Le contrat réel de R13 n'étant pas encore confirmé, le service simulé accepte
un **enveloppe d'événement générique** et renvoie un accusé de réception.
"""

from __future__ import annotations

import uuid

from django.utils import timezone

from .errors import MockOperationNotFound

__all__ = ["HANDLERS", "dispatch"]

SERVICE_NAME = "r13-mock"


def health(payload: dict, method: str = "GET") -> dict:
    """Sonde de disponibilité."""
    return {"status": "ok", "service": SERVICE_NAME}


def push_event(payload: dict, method: str = "POST") -> dict:
    """Accuse réception d'un événement applicatif."""
    event_type = str(payload.get("event_type") or "").strip()
    if not event_type:
        raise ValueError("Le champ « event_type » est obligatoire.")
    body = payload.get("payload") or {}
    if not isinstance(body, dict):
        raise ValueError("Le champ « payload » doit être un objet JSON.")
    return {
        "acknowledged": True,
        "event_id": f"R13-{uuid.uuid4().hex[:12].upper()}",
        "event_type": event_type,
        "source": payload.get("source") or "inconnue",
        "received_at": timezone.now().isoformat(),
    }


HANDLERS = {
    "health": health,
    "events.push": push_event,
}


def dispatch(operation: str, payload: dict, method: str = "POST") -> dict:
    """Route une opération vers son gestionnaire."""
    handler = HANDLERS.get(operation)
    if handler is None:
        raise MockOperationNotFound(f"Opération R13 inconnue : {operation}.")
    return handler(payload, method=method)
