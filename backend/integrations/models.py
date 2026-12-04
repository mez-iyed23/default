"""Journal des appels aux services externes.

Chaque appel (succès ou échec) laisse une trace exploitable : opération,
latence, statut HTTP, payloads masqués, identifiant de corrélation. Cela évite
de « deviner » pourquoi une synchronisation PROGRES a échoué.
"""

from __future__ import annotations

from django.db import models

from core.models import TimeStampedModel

__all__ = ["IntegrationLog", "IntegrationProvider", "IntegrationStatus"]


class IntegrationProvider(models.TextChoices):
    PROGRES = "progres", "PROGRES"
    R13 = "r13", "R13"


class IntegrationStatus(models.TextChoices):
    SUCCESS = "success", "Succès"
    FAILURE = "failure", "Échec"


class IntegrationLog(TimeStampedModel):
    """Trace d'un appel d'intégration."""

    provider = models.CharField("fournisseur", max_length=20, choices=IntegrationProvider.choices)
    operation = models.CharField("opération", max_length=64)
    status = models.CharField("statut", max_length=10, choices=IntegrationStatus.choices)
    http_status = models.PositiveSmallIntegerField("statut HTTP", null=True, blank=True)
    latency_ms = models.PositiveIntegerField("latence (ms)", null=True, blank=True)
    request_payload = models.JSONField("requête", null=True, blank=True)
    response_payload = models.JSONField("réponse", null=True, blank=True)
    error_code = models.CharField("code d'erreur", max_length=64, blank=True, default="")
    error_message = models.TextField("message d'erreur", blank=True, default="")
    external_id = models.CharField("identifiant externe", max_length=128, blank=True, default="")
    correlation_id = models.CharField(
        "identifiant de corrélation", max_length=64, blank=True, default="", db_index=True
    )

    class Meta:
        verbose_name = "journal d'intégration"
        verbose_name_plural = "journaux d'intégration"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["provider", "status"]),
            models.Index(fields=["provider", "operation", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.provider}/{self.operation} → {self.status}"
