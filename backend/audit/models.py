"""Événement d'audit.

Le journal est **append-only** : une fois écrit, un événement ne peut être ni
modifié ni supprimé, ni via le modèle, ni via le queryset, ni via l'API. Cette
protection est applicative (suffisante pour un prototype) ; en production, on
ajouterait un rôle PostgreSQL restreint et des déclencheurs SQL.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models

from core.exceptions import DomainError

__all__ = ["AuditEvent", "AuditImmutabilityError"]


class AuditImmutabilityError(DomainError):
    """Tentative de modification d'un événement d'audit."""

    status_code = 403
    code = "audit_immutable"
    default_message = (
        "Un événement d'audit est immuable : il ne peut être ni modifié ni supprimé."
    )


class AuditEventQuerySet(models.QuerySet):
    """Queryset qui refuse les écritures de masse."""

    def update(self, **kwargs):
        raise AuditImmutabilityError(
            "La mise à jour en masse du journal d'audit est interdite."
        )

    def delete(self):
        raise AuditImmutabilityError(
            "La suppression en masse du journal d'audit est interdite."
        )


class AuditEvent(models.Model):
    """Trace d'une action sensible."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
        verbose_name="auteur",
        help_text="Nul pour une action système.",
    )
    actor_matricule = models.CharField(
        "matricule de l'auteur",
        max_length=32,
        blank=True,
        default="",
        help_text="Instantané : reste lisible même si le compte est supprimé.",
    )
    action = models.CharField("action", max_length=64, db_index=True)
    target_type = models.CharField("type de cible", max_length=64, blank=True, default="")
    target_id = models.CharField("identifiant de cible", max_length=64, blank=True, default="")
    target_repr = models.CharField("représentation de cible", max_length=255, blank=True, default="")

    before = models.JSONField("état avant", null=True, blank=True)
    after = models.JSONField("état après", null=True, blank=True)
    reason = models.TextField("motif", blank=True, default="")
    metadata = models.JSONField("métadonnées", default=dict, blank=True)

    request_id = models.CharField("identifiant de requête", max_length=64, blank=True, default="")
    ip_address = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    user_agent = models.CharField("agent utilisateur", max_length=255, blank=True, default="")

    created_at = models.DateTimeField("créé le", auto_now_add=True, db_index=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        verbose_name = "événement d'audit"
        verbose_name_plural = "événements d'audit"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["target_type", "target_id"]),
            models.Index(fields=["actor", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M:%S} {self.action} {self.target_repr}".strip()

    # -- Immuabilité --------------------------------------------------------
    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise AuditImmutabilityError(
                "Un événement d'audit ne peut pas être modifié après création."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditImmutabilityError(
            "Un événement d'audit ne peut pas être supprimé."
        )
