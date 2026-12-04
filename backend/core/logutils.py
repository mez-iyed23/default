"""Utilitaires de journalisation.

Un filtre ajoute l'identifiant de requête à chaque enregistrement, ce qui
permet de relier une ligne de log à un événement d'audit.
"""

from __future__ import annotations

import logging

from core.context import get_request_id

__all__ = ["RequestIDFilter", "get_logger"]

_DEFAULT_LOGGER = "r2"


class RequestIDFilter(logging.Filter):
    """Injecte ``request_id`` dans le contexte de chaque log."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        if not hasattr(record, "request_id"):
            record.request_id = get_request_id()
        return True


def get_logger(name: str | None = None) -> logging.Logger:
    """Retourne un logger sous l'espace de noms ``r2``."""
    if not name:
        return logging.getLogger(_DEFAULT_LOGGER)
    if name == _DEFAULT_LOGGER or name.startswith(f"{_DEFAULT_LOGGER}."):
        return logging.getLogger(name)
    return logging.getLogger(f"{_DEFAULT_LOGGER}.{name}")
