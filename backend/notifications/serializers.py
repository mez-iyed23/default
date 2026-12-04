"""Serializers de notification."""

from __future__ import annotations

from rest_framework import serializers

from core.serializers import StandardModelSerializer

from .models import Notification

__all__ = ["NotificationSerializer"]


class NotificationSerializer(StandardModelSerializer):
    """Représentation d'une notification."""

    is_read = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "category",
            "level",
            "title",
            "message",
            "target_type",
            "target_id",
            "payload",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields
