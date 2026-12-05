"""Journal d'audit du module presences.

Le journal est celui du socle P1 (``audit.AuditEvent`` via ``log_event``) :
aucun modele d'audit n'est duplique ici. Les actions sont prefixees par
``attendance.`` pour rester filtrables.
"""
from __future__ import annotations

from typing import Any

from audit.services import log_event

ACTION_PREFIX = "attendance."


def action_name(action: str) -> str:
    """Nom d'action audite, prefixe par le module."""
    return f"{ACTION_PREFIX}{str(action).strip().lower()}"


def log(
    actor: Any,
    action: str,
    *,
    target: Any = None,
    request: Any = None,
    **detail: Any,
):
    """Ecrit un evenement d'audit P1 (jamais bloquant pour le flux metier)."""
    user = actor if getattr(actor, "is_authenticated", False) else None
    return log_event(
        action=action_name(action),
        actor=user,
        target=target,
        metadata=detail,
        request=request,
    )
