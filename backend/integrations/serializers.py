"""Serializers d'intégration (journal et synchronisation)."""

from __future__ import annotations

from rest_framework import serializers

from core.serializers import StandardModelSerializer

from .models import IntegrationLog

__all__ = ["IntegrationLogSerializer", "ProgresSyncRequestSerializer"]


class IntegrationLogSerializer(StandardModelSerializer):
    """Ligne du journal d'intégration (lecture seule)."""

    class Meta:
        model = IntegrationLog
        fields = [
            "id",
            "created_at",
            "provider",
            "operation",
            "status",
            "http_status",
            "latency_ms",
            "request_payload",
            "response_payload",
            "error_code",
            "error_message",
            "external_id",
            "correlation_id",
        ]
        read_only_fields = fields


class ProgresSyncRequestSerializer(serializers.Serializer):
    """Paramètres d'une synchronisation PROGRES."""

    program_code = serializers.CharField(required=False, allow_blank=True, default="")
    dry_run = serializers.BooleanField(required=False, default=False)
