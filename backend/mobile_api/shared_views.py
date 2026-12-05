"""Notifications in-app partagées par les deux portails mobiles."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from authorization.permissions import IsActiveAuthenticated
from core.exceptions import NotFoundError
from notifications.services import mark_all_read, unread_count

from .services import notifications_payload


class MobileNotificationsView(APIView):
    """Boîte de réception de l'utilisateur connecté (`GET`)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        return Response(notifications_payload(request.user))


class MobileNotificationReadView(APIView):
    """Marque une notification comme lue (`POST {id}/read/`)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk: int):
        from notifications.models import Notification

        notification = Notification.objects.filter(
            pk=pk, recipient=request.user
        ).first()
        if notification is None:
            raise NotFoundError("الإشعار غير موجود.")
        notification.mark_read()
        return Response(
            {
                "id": notification.pk,
                "is_read": True,
                "unread": unread_count(request.user),
            }
        )


class MobileNotificationsReadAllView(APIView):
    """Marque toutes les notifications comme lues (`POST read-all/`)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        updated = mark_all_read(request.user)
        return Response(
            {"updated": updated, "unread": 0}, status=status.HTTP_200_OK
        )
