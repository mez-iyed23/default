"""Serializer du journal d'audit (lecture seule)."""

from __future__ import annotations

from rest_framework import serializers

from core.serializers import StandardModelSerializer

from .models import AuditEvent

__all__ = ["AuditEventSerializer"]


class AuditEventSerializer(StandardModelSerializer):
    """Représentation d'un événement d'audit."""

    actor = serializers.SerializerMethodField()

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "created_at",
            "actor",
            "actor_matricule",
            "action",
            "target_type",
            "target_id",
            "target_repr",
            "before",
            "after",
            "reason",
            "metadata",
            "request_id",
            "ip_address",
            "user_agent",
        ]
        read_only_fields = fields

    def get_actor(self, obj) -> dict | None:
        if obj.actor_id is None:
            return None
        return {
            "id": obj.actor_id,
            "matricule": obj.actor.matricule,
            "nom_complet": obj.actor.nom_complet,
        }
