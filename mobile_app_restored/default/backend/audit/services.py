"""Service d'écriture du journal d'audit.

Utilisation typique ::

    from audit.constants import AuditAction
    from audit.services import log_event

    log_event(
        action=AuditAction.ROLE_ASSIGNED,
        actor=request.user,
        target=grant,
        after={"role": "A2"},
        request=request,
    )

Aucune donnée sensible (mot de passe, jeton, clé d'API) n'est écrite : les
valeurs sont masquées récursivement avant stockage.
"""

from __future__ import annotations

from typing import Any

from core.context import get_request_id
from core.utils import get_client_ip, json_safe, redact

from .models import AuditEvent

__all__ = ["log_event", "snapshot"]


def snapshot(instance, fields: list[str] | None = None, *, exclude=()) -> dict[str, Any]:
    """Instantané JSON d'une instance pour ``before``/``after``."""
    if instance is None:
        return {}
    excluded = set(exclude)
    names = fields or [field.name for field in instance._meta.concrete_fields]
    data: dict[str, Any] = {}
    for name in names:
        if name in excluded or not hasattr(instance, name):
            continue
        data[name] = getattr(instance, name)
    return json_safe(redact(data))


def _resolve_target(target) -> tuple[str, str, str]:
    """Retourne ``(type, identifiant, représentation)`` d'une cible."""
    if target is None:
        return "", "", ""
    if isinstance(target, str):
        return "", "", target[:255]
    meta = target._meta
    target_type = f"{meta.app_label}.{meta.model_name}"
    target_id = str(getattr(target, "pk", "") or "")
    return target_type, target_id, str(target)[:255]


def log_event(
    *,
    action: str,
    actor=None,
    target=None,
    before: Any = None,
    after: Any = None,
    reason: str = "",
    metadata: dict | None = None,
    request=None,
    request_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditEvent:
    """Enregistre un événement d'audit.

    L'acteur est déduit de la requête si elle est fournie et non fourni
    explicitement. ``actor=None`` signifie « action système ».
    """
    if actor is None and request is not None:
        candidate = getattr(request, "user", None)
        if candidate is not None and getattr(candidate, "is_authenticated", False):
            actor = candidate

    target_type, target_id, target_repr = _resolve_target(target)

    resolved_request_id = (
        request_id
        or (getattr(request, "request_id", "") if request is not None else "")
        or get_request_id()
    )

    resolved_ip = ip_address or (get_client_ip(request) if request is not None else None)
    resolved_agent = user_agent or (
        request.META.get("HTTP_USER_AGENT", "")[:255] if request is not None else ""
    )

    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_matricule=getattr(actor, "matricule", "") or "",
        action=action,
        target_type=target_type,
        target_id=target_id,
        target_repr=target_repr,
        before=json_safe(redact(before)) if before is not None else None,
        after=json_safe(redact(after)) if after is not None else None,
        reason=reason or "",
        metadata=json_safe(redact(metadata or {})),
        request_id=resolved_request_id or "",
        ip_address=resolved_ip,
        user_agent=resolved_agent or "",
    )
