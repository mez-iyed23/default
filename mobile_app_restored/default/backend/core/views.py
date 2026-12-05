"""Sonde de disponibilité de l'API."""

from __future__ import annotations

from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from config.settings import API_VERSION, INTEGRATIONS_MODE, PROJECT_NAME
from database.health import check_database

__all__ = ["HealthCheckView"]


class HealthCheckView(APIView):
    """Retourne l'état du service et de ses dépendances.

    Accessible sans authentification : utile pour vérifier rapidement qu'un
    poste de développement est correctement configuré (``/api/v1/health/``).
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes: list = []

    @extend_schema(
        tags=["Santé"],
        summary="État du service",
        description=(
            "Vérifie que l'application répond et que la base de données est "
            "joignable. Répond 503 si une dépendance essentielle est en panne."
        ),
        request=None,
        responses={
            200: OpenApiResponse(description="Service et base de données disponibles."),
            503: OpenApiResponse(description="Une dépendance est indisponible."),
        },
    )
    def get(self, request):
        database = check_database()
        healthy = database["ok"]
        payload = {
            "status": "ok" if healthy else "degraded",
            "project": PROJECT_NAME,
            "version": API_VERSION,
            "timestamp": timezone.now().isoformat(),
            "integrations_mode": INTEGRATIONS_MODE,
            "checks": {"database": database},
        }
        return Response(
            payload,
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
