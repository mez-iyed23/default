"""Fonctions utilitaires transverses (masquage, contexte, sérialisation)."""

from __future__ import annotations

import datetime as _dt
import decimal
import uuid
from typing import Any, Iterable, Mapping

__all__ = [
    "SENSITIVE_KEY_FRAGMENTS",
    "get_client_ip",
    "is_sensitive_key",
    "json_safe",
    "model_snapshot",
    "redact",
]

#: Fragments de clé dont la valeur ne doit jamais apparaître dans un log,
#: un audit ou un payload d'intégration.
SENSITIVE_KEY_FRAGMENTS: tuple[str, ...] = (
    "password",
    "passwd",
    "pwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "private_key",
    "sessionid",
    "csrf",
    "cookie",
)

REDACTED = "***"


def is_sensitive_key(key: Any) -> bool:
    """Indique si une clé doit être masquée."""
    if not isinstance(key, str):
        return False
    lowered = key.lower()
    return any(fragment in lowered for fragment in SENSITIVE_KEY_FRAGMENTS)


def redact(value: Any, *, depth: int = 0) -> Any:
    """Retourne une copie de ``value`` avec les valeurs sensibles masquées.

    Les structures imbriquées (``dict``/``list``/``tuple``) sont parcourues.
    La profondeur est bornée pour éviter les structures cycliques.
    """
    if depth > 8:
        return REDACTED
    if isinstance(value, Mapping):
        return {
            key: (REDACTED if is_sensitive_key(key) else redact(item, depth=depth + 1))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [redact(item, depth=depth + 1) for item in value]
    return value


def json_safe(value: Any) -> Any:
    """Convertit une valeur Python en structure sérialisable en JSON."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (uuid.UUID,)):
        return str(value)
    if isinstance(value, (_dt.datetime, _dt.date, _dt.time)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    return str(value)


def model_snapshot(
    instance: Any,
    fields: Iterable[str] | None = None,
    *,
    exclude: Iterable[str] = (),
) -> dict[str, Any]:
    """Produit un instantané JSON d'une instance de modèle.

    ``fields`` restreint les champs conservés ; ``exclude`` les retire. Les
    clés sensibles sont masquées systématiquement.
    """
    if instance is None:
        return {}
    excluded = set(exclude)
    names = list(fields) if fields is not None else [
        field.name
        for field in instance._meta.concrete_fields  # noqa: SLF001
    ]
    snapshot: dict[str, Any] = {}
    for name in names:
        if name in excluded or not hasattr(instance, name):
            continue
        value = getattr(instance, name)
        if is_sensitive_key(name):
            snapshot[name] = REDACTED
            continue
        snapshot[name] = json_safe(value)
    return snapshot


def get_client_ip(request: Any) -> str | None:
    """Retourne l'adresse IP du client, ou ``None`` si indéterminable.

    ``X-Forwarded-For`` n'est pris en compte que pour la première entrée, et le
    résultat reste un simple indice d'audit : il n'est jamais utilisé pour une
    décision d'autorisation.
    """
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        candidate = forwarded.split(",")[0].strip()
    else:
        candidate = request.META.get("REMOTE_ADDR", "").strip()
    if not candidate:
        return None
    if ":" in candidate:
        # IPv6 : on garde la notation brute, Django la valide.
        return candidate[:64]
    return candidate[:45]
