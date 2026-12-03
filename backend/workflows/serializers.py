"""Serializers de workflow."""

from __future__ import annotations

from rest_framework import serializers

from core.serializers import StandardModelSerializer

from .models import WorkflowRequest

__all__ = [
    "WorkflowCreateSerializer",
    "WorkflowDecisionSerializer",
    "WorkflowRequestSerializer",
]


class WorkflowRequestSerializer(StandardModelSerializer):
    """Demande de workflow (lecture)."""

    request_type_label = serializers.CharField(
        source="get_request_type_display", read_only=True
    )
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    submitted_by = serializers.SerializerMethodField()
    decided_by = serializers.SerializerMethodField()
    can_decide = serializers.SerializerMethodField()

    class Meta:
        model = WorkflowRequest
        fields = [
            "id",
            "request_type",
            "request_type_label",
            "title",
            "description",
            "payload",
            "status",
            "status_label",
            "submitted_by",
            "submitted_at",
            "decided_by",
            "decided_at",
            "decision_reason",
            "target_type",
            "target_id",
            "can_decide",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def _user_ref(self, user) -> dict | None:
        if user is None:
            return None
        return {
            "id": user.pk,
            "matricule": user.matricule,
            "nom_complet": user.nom_complet,
        }

    def get_submitted_by(self, obj) -> dict | None:
        return self._user_ref(obj.submitted_by)

    def get_decided_by(self, obj) -> dict | None:
        return self._user_ref(obj.decided_by)

    def get_can_decide(self, obj) -> bool:
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return False
        from .services import can_decide

        return can_decide(request.user, obj)


class WorkflowCreateSerializer(serializers.Serializer):
    """Soumission d'une demande."""

    request_type = serializers.ChoiceField(choices=WorkflowRequest.Type.choices)
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    payload = serializers.JSONField(required=False, default=dict)
    target_type = serializers.CharField(required=False, allow_blank=True, default="")
    target_id = serializers.CharField(required=False, allow_blank=True, default="")


class WorkflowDecisionSerializer(serializers.Serializer):
    """Motif d'une décision (obligatoire en cas de rejet)."""

    reason = serializers.CharField(required=False, allow_blank=True, default="")
