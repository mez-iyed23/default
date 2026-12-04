"""Notification in-app destinée à un utilisateur."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

__all__ = ["Notification"]


class Notification(TimeStampedModel):
    """Message adressé à un utilisateur, avec état de lecture."""

    class Level(models.TextChoices):
        INFO = "info", "Information"
        SUCCESS = "success", "Succès"
        WARNING = "warning", "Avertissement"
        ERROR = "error", "Erreur"

    class Category(models.TextChoices):
        SYSTEME = "systeme", "Système"
        AUTHENTIFICATION = "authentification", "Authentification"
        AUTORISATION = "autorisation", "Autorisation"
        ACADEMIQUE = "academique", "Académique"
        WORKFLOW = "workflow", "Workflow"
        INTEGRATION = "integration", "Intégration"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="destinataire",
    )
    category = models.CharField(
        "catégorie", max_length=20, choices=Category.choices, default=Category.SYSTEME
    )
    level = models.CharField(
        "niveau", max_length=10, choices=Level.choices, default=Level.INFO
    )
    title = models.CharField("titre", max_length=150)
    message = models.TextField("message")
    target_type = models.CharField("type de cible", max_length=64, blank=True, default="")
    target_id = models.CharField("identifiant de cible", max_length=64, blank=True, default="")
    payload = models.JSONField("données", default=dict, blank=True)
    read_at = models.DateTimeField("lue le", null=True, blank=True)
    dedup_key = models.CharField(
        "clé de déduplication",
        max_length=120,
        blank=True,
        default="",
        help_text="Empêche de créer deux fois la même notification.",
    )

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedup_key"],
                condition=~models.Q(dedup_key=""),
                name="uniq_notification_dedup_key_per_recipient",
            )
        ]
        indexes = [
            models.Index(fields=["recipient", "read_at"]),
            models.Index(fields=["recipient", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.level}] {self.title} → {self.recipient_id}"

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def mark_read(self, when=None) -> "Notification":
        """Marque la notification comme lue (idempotent)."""
        if self.read_at is None:
            self.read_at = when or timezone.now()
            self.save(update_fields=["read_at", "updated_at"])
        return self
