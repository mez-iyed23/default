"""Exceptions levées par les services simulés.

Elles imitent les réponses d'une vraie API : opération inconnue (404) ou
enregistrement inexistant (404), requête invalide (400).
"""

from __future__ import annotations

__all__ = ["MockOperationNotFound", "MockRecordNotFound"]


class MockOperationNotFound(LookupError):
    """Opération non implémentée par le service simulé (→ HTTP 404)."""


class MockRecordNotFound(LookupError):
    """Enregistrement inexistant côté service simulé (→ HTTP 404)."""
