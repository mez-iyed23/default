"""Mixin d'audit pour les vues DRF de type ``ModelViewSet``.

Il évite de dupliquer la même logique d'audit dans chaque module ::

    class ModuleViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
        audit_fields = ["code", "name", "is_active"]
"""

from __future__ import annotations

from audit.constants import AuditAction
from audit.services import log_event, snapshot

__all__ = ["AuditedModelViewSetMixin"]


class AuditedModelViewSetMixin:
    """Journalise automatiquement création, modification et suppression."""

    audit_created_action = AuditAction.ACADEMIC_CREATED
    audit_updated_action = AuditAction.ACADEMIC_UPDATED
    audit_deleted_action = AuditAction.ACADEMIC_DELETED
    #: Champs conservés dans ``before``/``after`` (``None`` = tous).
    audit_fields: list[str] | None = None

    def perform_create(self, serializer):
        instance = serializer.save()
        log_event(
            action=self.audit_created_action,
            actor=getattr(self.request, "user", None),
            target=instance,
            after=snapshot(instance, self.audit_fields),
            request=self.request,
        )
        return instance

    def perform_update(self, serializer):
        before = snapshot(serializer.instance, self.audit_fields)
        instance = serializer.save()
        log_event(
            action=self.audit_updated_action,
            actor=getattr(self.request, "user", None),
            target=instance,
            before=before,
            after=snapshot(instance, self.audit_fields),
            request=self.request,
        )
        return instance

    def perform_destroy(self, instance):
        log_event(
            action=self.audit_deleted_action,
            actor=getattr(self.request, "user", None),
            target=instance,
            before=snapshot(instance, self.audit_fields),
            request=self.request,
        )
        instance.delete()
