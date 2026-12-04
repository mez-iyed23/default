"""API des intégrations externes."""

from __future__ import annotations

from drf_spectacular.utils import OpenApiResponse, extend_schema
from django.conf import settings
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from authorization.permissions import IsTopAuthority, RoleBasedAccess
from core.exceptions import ValidationError

from .models import IntegrationLog
from .serializers import IntegrationLogSerializer, ProgresSyncRequestSerializer
from .services import available_providers, get_client
from .sync import sync_students_from_progres

__all__ = ["IntegrationHealthView", "IntegrationLogViewSet", "ProgresSyncView"]


class IntegrationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Journal des appels externes (N2 / N3)."""

    queryset = IntegrationLog.objects.all()
    serializer_class = IntegrationLogSerializer
    permission_classes = [RoleBasedAccess]
    read_roles = ("N2", "N3")
    write_roles: tuple = ()
    search_fields = ["operation", "error_message", "external_id", "correlation_id"]
    ordering_fields = ["created_at", "latency_ms"]

    def get_queryset(self):
        queryset = super().get_queryset()
        provider = self.request.query_params.get("provider")
        if provider:
            queryset = queryset.filter(provider=provider.lower())
        state = self.request.query_params.get("status")
        if state:
            queryset = queryset.filter(status=state.lower())
        operation = self.request.query_params.get("operation")
        if operation:
            queryset = queryset.filter(operation=operation)
        return queryset.order_by("-created_at")


class ProgresSyncView(APIView):
    """Déclenche la synchronisation des étudiants PROGRES."""

    permission_classes = [IsTopAuthority]

    @extend_schema(
        tags=["Intégrations"],
        summary="Synchroniser les étudiants PROGRES",
        request=ProgresSyncRequestSerializer,
        responses={200: OpenApiResponse(description="Compteurs de synchronisation.")},
    )
    def post(self, request):
        serializer = ProgresSyncRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        counters = sync_students_from_progres(
            actor=request.user,
            request=request,
            program_code=data.get("program_code") or None,
            dry_run=data.get("dry_run", False),
        )
        return Response(counters, status=status.HTTP_200_OK)


class IntegrationHealthView(APIView):
    """État des services externes simulés."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Intégrations"],
        summary="État des intégrations",
        responses={200: OpenApiResponse(description="Disponibilité par fournisseur.")},
    )
    def get(self, request):
        provider = (request.query_params.get("provider") or "").strip().lower()
        providers = [provider] if provider else available_providers()
        if provider and provider not in available_providers():
            raise ValidationError(f"Fournisseur inconnu : {provider}.")

        results = {}
        for name in providers:
            try:
                results[name] = {"ok": True, "response": get_client(name).health()}
            except Exception as exc:  # noqa: BLE001 - diagnostic agrégé
                results[name] = {"ok": False, "error": type(exc).__name__}

        healthy = all(item["ok"] for item in results.values())
        return Response(
            {
                "mode": settings.INTEGRATIONS_MODE,
                "healthy": healthy,
                "providers": results,
                "known": available_providers(),
            },
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
