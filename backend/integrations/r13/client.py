"""Client R13.

Le contrat précis des échanges avec R13 n'est pas encore stabilisé côté
établissement. Plutôt que d'inventer des points d'entrée métier qui seraient
faux, ce client expose un **contrat générique d'événements** :

``POST events.push``
    Corps : ``{"event_type": "module.published", "payload": {...},
    "source": "r2-pedagogie"}``.
    Réponse : ``{"acknowledged": true, "event_id": "...",
    "event_type": "...", "received_at": "..."}``.

``GET health``
    Réponse : ``{"status": "ok", "service": "r13-mock"}``.

Les opérations métier réelles (relevés, attestations, ...) seront ajoutées
comme de nouvelles méthodes une fois le contrat confirmé ; le transport, la
journalisation et la gestion d'erreurs resteront identiques.
"""

from __future__ import annotations

from core.exceptions import ValidationError

from ..base import BaseIntegrationClient
from ..models import IntegrationProvider

__all__ = ["R13Client"]

ALLOWED_SOURCES = ("r2-pedagogie",)


class R13Client(BaseIntegrationClient):
    """Émission d'événements vers R13."""

    provider = IntegrationProvider.R13

    def health(self) -> dict:
        return self.call("health", {}, method="GET")

    def push_event(self, event_type: str, payload: dict | None = None, *, source: str = "r2-pedagogie") -> dict:
        """Transmet un événement à R13 et retourne l'accusé de réception."""
        normalized = (event_type or "").strip()
        if not normalized:
            raise ValidationError("Le type d'événement est obligatoire.")
        if len(normalized) > 64:
            raise ValidationError("Le type d'événement est trop long (64 caractères max).")
        if source not in ALLOWED_SOURCES:
            raise ValidationError(f"Source d'événement non autorisée : {source}.")

        data = self.call(
            "events.push",
            {"event_type": normalized, "payload": payload or {}, "source": source},
        )
        if not isinstance(data, dict) or not data.get("acknowledged"):
            from core.exceptions import IntegrationError

            raise IntegrationError(
                "R13 n'a pas accusé réception de l'événement.",
                details={"event_type": normalized},
            )
        return data
