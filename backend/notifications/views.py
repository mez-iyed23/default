"""API des notifications de l'utilisateur connecté."""

from __future__ import annotations

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from authorization.permissions import IsActiveAuthenticated

from .models import Notification
from .serializers import NotificationSerializer
from .services import mark_all_read, unread_count

__all__ = ["NotificationViewSet"]


class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Boîte de réception de l'utilisateur connecté.

    Le queryset est **toujours** filtré sur ``request.user`` : un utilisateur ne
    peut ni lister ni lire les notifications d'un autre.
    """

    # Queryset de référence : permet à drf-spectacular de typer ``{id}``.
    # ``get_queryset`` applique systématiquement le filtre par destinataire.
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    permission_classes = [IsActiveAuthenticated]

    def get_queryset(self):
        queryset = Notification.objects.filter(recipient=self.request.user)
        is_read = self.request.query_params.get("is_read")
        if is_read is not None:
            should_be_read = is_read.lower() in {"1", "true", "oui"}
            queryset = queryset.filter(
                read_at__isnull=not should_be_read
            )
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)
        return queryset.order_by("-created_at")

    @extend_schema(
        tags=["Notifications"],
        summary="Marquer comme lue",
        request=None,
        responses={200: NotificationSerializer},
    )
    @action(detail=True, methods=["post"], url_path="read")
    def mark_read(self, request, pk=None):
        notification = self.get_object()
        notification.mark_read()
        return Response(NotificationSerializer(notification).data)

    @extend_schema(
        tags=["Notifications"],
        summary="Tout marquer comme lu",
        request=None,
        responses={200: OpenApiResponse(description="Nombre de notifications mises à jour.")},
    )
    @action(detail=False, methods=["post"], url_path="read-all")
    def mark_all(self, request):
        updated = mark_all_read(request.user)
        return Response({"updated": updated})

    @extend_schema(
        tags=["Notifications"],
        summary="Nombre de non-lues",
        responses={200: OpenApiResponse(description="Compteur de notifications non lues.")},
    )
    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread(self, request):
        return Response({"unread": unread_count(request.user)})
