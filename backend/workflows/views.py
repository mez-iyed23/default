"""API du workflow partagé."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from authorization.permissions import IsActiveAuthenticated
from authorization.services import has_any_role
from core.exceptions import ValidationError

from .models import WorkflowRequest
from .serializers import (
    WorkflowCreateSerializer,
    WorkflowDecisionSerializer,
    WorkflowRequestSerializer,
)
from .services import (
    approve_request,
    cancel_request,
    reject_request,
    submit_request,
)

__all__ = ["WorkflowRequestViewSet"]

APPROVER_ROLE_CODES = ("N1", "N2", "N3")


class WorkflowRequestViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Demandes de workflow.

    Un utilisateur voit ses propres demandes ; les rôles de pilotage voient
    toutes les demandes qu'ils peuvent traiter.
    """

    queryset = WorkflowRequest.objects.select_related("submitted_by", "decided_by")
    serializer_class = WorkflowRequestSerializer
    permission_classes = [IsActiveAuthenticated]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not (user.is_superuser or has_any_role(user, APPROVER_ROLE_CODES)):
            queryset = queryset.filter(submitted_by=user)

        state = self.request.query_params.get("status")
        if state:
            queryset = queryset.filter(status=state.lower())
        request_type = self.request.query_params.get("request_type")
        if request_type:
            queryset = queryset.filter(request_type=request_type.lower())
        mine = self.request.query_params.get("mine")
        if mine is not None and mine.lower() in {"1", "true", "oui"}:
            queryset = queryset.filter(submitted_by=user)
        return queryset.order_by("-created_at")

    @extend_schema(
        tags=["Workflows"],
        summary="Soumettre une demande",
        request=WorkflowCreateSerializer,
        responses={201: WorkflowRequestSerializer},
    )
    def create(self, request, *args, **kwargs):
        serializer = WorkflowCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        workflow = submit_request(
            actor=request.user, request=request, **serializer.validated_data
        )
        return Response(
            WorkflowRequestSerializer(workflow, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        tags=["Workflows"],
        summary="Approuver une demande",
        request=WorkflowDecisionSerializer,
        responses={200: WorkflowRequestSerializer},
    )
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        workflow = self.get_object()
        decision = WorkflowDecisionSerializer(data=request.data or {})
        decision.is_valid(raise_exception=True)
        updated = approve_request(
            workflow,
            actor=request.user,
            reason=decision.validated_data.get("reason", ""),
            request=request,
        )
        return Response(
            WorkflowRequestSerializer(updated, context={"request": request}).data
        )

    @extend_schema(
        tags=["Workflows"],
        summary="Rejeter une demande",
        request=WorkflowDecisionSerializer,
        responses={200: WorkflowRequestSerializer},
    )
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        workflow = self.get_object()
        decision = WorkflowDecisionSerializer(data=request.data or {})
        decision.is_valid(raise_exception=True)
        reason = decision.validated_data.get("reason", "")
        if not reason.strip():
            raise ValidationError(
                {"reason": "Un motif est obligatoire pour rejeter une demande."}
            )
        updated = reject_request(
            workflow, actor=request.user, reason=reason, request=request
        )
        return Response(
            WorkflowRequestSerializer(updated, context={"request": request}).data
        )

    @extend_schema(
        tags=["Workflows"],
        summary="Annuler une demande",
        request=WorkflowDecisionSerializer,
        responses={200: WorkflowRequestSerializer},
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        workflow = self.get_object()
        decision = WorkflowDecisionSerializer(data=request.data or {})
        decision.is_valid(raise_exception=True)
        updated = cancel_request(
            workflow,
            actor=request.user,
            reason=decision.validated_data.get("reason", ""),
            request=request,
        )
        return Response(
            WorkflowRequestSerializer(updated, context={"request": request}).data
        )
