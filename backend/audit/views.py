"""Consultation du journal d'audit (lecture seule)."""

from __future__ import annotations

from rest_framework import viewsets

from authorization.permissions import RoleBasedAccess

from .models import AuditEvent
from .serializers import AuditEventSerializer

__all__ = ["AuditEventViewSet"]


class AuditEventViewSet(viewsets.ReadOnlyModelViewSet):
    """Journal d'audit réservé au pilotage (N2, N3).

    Aucune route d'écriture n'est exposée : le journal ne s'alimente que par
    ``audit.services.log_event``.
    """

    queryset = AuditEvent.objects.select_related("actor")
    serializer_class = AuditEventSerializer
    permission_classes = [RoleBasedAccess]
    read_roles = ("N2", "N3")
    write_roles: tuple = ()
    # Seules les lectures existent : toute autre méthode est refusée.
    http_method_names = ["get", "head", "options"]
    search_fields = ["action", "target_type", "target_repr", "actor__matricule", "request_id"]
    ordering_fields = ["created_at", "action"]

    def get_queryset(self):
        queryset = super().get_queryset()
        action = self.request.query_params.get("action")
        if action:
            queryset = queryset.filter(action=action)
        target_type = self.request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type=target_type)
        target_id = self.request.query_params.get("target_id")
        if target_id:
            queryset = queryset.filter(target_id=target_id)
        actor = self.request.query_params.get("actor")
        if actor:
            queryset = queryset.filter(actor_matricule__iexact=actor)
        since = self.request.query_params.get("since")
        if since:
            queryset = queryset.filter(created_at__gte=since)
        return queryset.order_by("-created_at")
