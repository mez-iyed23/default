"""Stockage de l'identifiant de requête courant.

L'identifiant est posé par ``core.middleware.RequestIDMiddleware`` et relu par
les logs et l'audit, y compris dans du code qui n'a pas accès à l'objet
``request`` (services, tâches synchrones).
"""

from __future__ import annotations

import uuid
from contextvars import ContextVar, Token
from typing import Optional

__all__ = [
    "HEADER_NAME",
    "MAX_LENGTH",
    "get_request_id",
    "new_request_id",
    "reset_request_id",
    "sanitize_request_id",
    "set_request_id",
]

HEADER_NAME = "X-Request-ID"
MAX_LENGTH = 64
DEFAULT_REQUEST_ID = "-"

_request_id: ContextVar[str] = ContextVar("r2_request_id", default=DEFAULT_REQUEST_ID)


def new_request_id() -> str:
    """Génère un identifiant de requête opaque."""
    return uuid.uuid4().hex


def sanitize_request_id(value: Optional[str]) -> str:
    """Nettoie un identifiant fourni par le client (log injection / taille)."""
    if not value:
        return ""
    cleaned = "".join(
        char for char in str(value) if char.isalnum() or char in {"-", "_", "."}
    )
    return cleaned[:MAX_LENGTH]


def set_request_id(value: str) -> Token:
    """Pose l'identifiant courant et retourne le jeton de réinitialisation."""
    return _request_id.set(value or DEFAULT_REQUEST_ID)


def reset_request_id(token: Token) -> None:
    """Restaure l'identifiant précédent."""
    try:
        _request_id.reset(token)
    except (ValueError, RuntimeError):  # pragma: no cover - contexte différent
        _request_id.set(DEFAULT_REQUEST_ID)


def get_request_id() -> str:
    """Retourne l'identifiant de la requête courante (``-`` hors requête)."""
    return _request_id.get()
