"""Demande de workflow (soumission puis décision)."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

__all__ = ["WorkflowRequest"]


class WorkflowRequest(TimeStampedModel):
    """Demande soumise à validation.

    Cycle de vie : ``submitted`` → ``approved`` | ``rejected`` | ``cancelled``.
    Aucun retour en arrière : une demande décidée reste décidée (l'historique
    est dans le journal d'audit).
    """

    class Type(models.TextChoices):
        REGISTRATION = "registration", "Inscription / compte"
        MODULE_CREATION = "module_creation", "Création de module"
        SCHEDULE_PUBLICATION = "schedule_publication", "Publication d'emploi du temps"
        RESOURCE_PUBLICATION = "resource_publication", "Publication de ressources"
        OTHER = "other", "Autre"

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Soumis"
        APPROVED = "approved", "Approuvé"
        REJECTED = "rejected", "Rejeté"
        CANCELLED = "cancelled", "Annulé"

    request_type = models.CharField("type", max_length=32, choices=Type.choices)
    title = models.CharField("titre", max_length=200)
    description = models.TextField("description", blank=True, default="")
    payload = models.JSONField("données", default=dict, blank=True)
    status = models.CharField(
        "statut", max_length=16, choices=Status.choices, default=Status.SUBMITTED
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workflow_requests",
        verbose_name="soumis par",
    )
    submitted_at = models.DateTimeField("soumis le", auto_now_add=True)

    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workflow_decisions",
        verbose_name="décidé par",
    )
    decided_at = models.DateTimeField("décidé le", null=True, blank=True)
    decision_reason = models.TextField("motif de la décision", blank=True, default="")

    target_type = models.CharField("type de cible", max_length=64, blank=True, default="")
    target_id = models.CharField("identifiant de cible", max_length=64, blank=True, default="")

    class Meta:
        verbose_name = "demande de workflow"
        verbose_name_plural = "demandes de workflow"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["request_type", "status"]),
            models.Index(fields=["submitted_by", "status"]),
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.get_request_type_display()} — {self.title} [{self.status}]"

    @property
    def is_open(self) -> bool:
        """Vrai tant que la demande attend une décision."""
        return self.status == self.Status.SUBMITTED
