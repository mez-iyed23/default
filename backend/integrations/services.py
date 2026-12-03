"""Accès aux clients d'intégration."""

from __future__ import annotations

from core.exceptions import ValidationError

from .base import BaseIntegrationClient
from .models import IntegrationProvider
from .progres.client import ProgresClient
from .r13.client import R13Client

__all__ = ["available_providers", "get_client"]

_CLIENTS: dict[str, type[BaseIntegrationClient]] = {
    IntegrationProvider.PROGRES: ProgresClient,
    IntegrationProvider.R13: R13Client,
}


def available_providers() -> list[str]:
    """Liste des fournisseurs connus."""
    return sorted(_CLIENTS)


def get_client(provider: str) -> BaseIntegrationClient:
    """Retourne une instance de client pour un fournisseur."""
    key = (provider or "").strip().lower()
    client_class = _CLIENTS.get(key)
    if client_class is None:
        raise ValidationError(
            f"Fournisseur inconnu : {provider}. Valeurs possibles : "
            + ", ".join(available_providers())
        )
    return client_class()
