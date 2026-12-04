"""Services externes simulés.

Ces modules remplacent PROGRES et R13. Ils ne contactent **aucun** système
réel et ne contiennent aucun secret : ce sont des jeux de données déterministes
et des gestionnaires d'opérations, branchés sur ``MockTransport``.

Pour brancher un vrai service, il suffit de passer ``INTEGRATIONS_MODE=http`` et
de renseigner les URL : les clients et le journal d'intégration ne changent pas.
"""

from __future__ import annotations

from . import progres, r13
from .errors import MockOperationNotFound, MockRecordNotFound

__all__ = [
    "MockOperationNotFound",
    "MockRecordNotFound",
    "available_operations",
    "dispatch",
]

_DISPATCHERS = {
    "progres": progres.dispatch,
    "r13": r13.dispatch,
}


def dispatch(provider: str, operation: str, payload: dict | None = None, method: str = "POST") -> dict:
    """Exécute une opération simulée pour un fournisseur."""
    dispatcher = _DISPATCHERS.get((provider or "").lower())
    if dispatcher is None:
        raise MockOperationNotFound(f"Fournisseur simulé inconnu : {provider}.")
    return dispatcher(operation, payload or {}, method=method)


def available_operations(provider: str) -> list[str]:
    """Liste les opérations simulées d'un fournisseur."""
    module = {"progres": progres, "r13": r13}.get((provider or "").lower())
    if module is None:
        return []
    return sorted(module.HANDLERS)
