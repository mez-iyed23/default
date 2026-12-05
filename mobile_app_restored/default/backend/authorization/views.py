"""Vues d'autorisation."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.exceptions import ValidationError

from .models import Role, UserRole
from .permissions import IsActiveAuthenticated, IsTopAuthority
from .serializers import RoleSerializer, UserRoleCreateSerializer, UserRoleSerializer
from .services import assign_role, has_any_role, revoke_role

__all__ = ["RoleViewSet", "UserRoleViewSet"]


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """Consultation du référentiel des rôles.

    Le référentiel est en lecture seule via l'API : sa modification passe par
    les migrations et la commande ``seed_roles``, jamais par un client.
    """

    queryset = Role.objects.all().prefetch_related("permissions__content_type")
    serializer_class = RoleSerializer
    permission_classes = [IsActiveAuthenticated]
    pagination_class = None
    search_fields = ["code", "label"]
    ordering_fields = ["authority_level", "code"]


class UserRoleViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Attributions de rôles.

    * un utilisateur voit ses propres attributions ;
    * l'autorité supérieure (N3) voit tout et peut attribuer / retirer.
    """

    queryset = UserRole.objects.select_related(
        "user", "role", "faculty", "department", "program", "granted_by"
    )
    permission_classes = [IsActiveAuthenticated]
    filterset_fields: list = []

    def get_serializer_class(self):
        if self.action == "create":
            return UserRoleCreateSerializer
        return UserRoleSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not (user.is_superuser or has_any_role(user, ("N3",))):
            queryset = queryset.filter(user=user)

        user_id = self.request.query_params.get("user")
        if user_id and (user.is_superuser or has_any_role(user, ("N3",))):
            queryset = queryset.filter(user_id=user_id)
        role_code = self.request.query_params.get("role")
        if role_code:
            queryset = queryset.filter(role__code=role_code.upper())
        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            queryset = queryset.filter(
                is_active=is_active.lower() in {"1", "true", "oui"}
            )
        return queryset.order_by("-granted_at")

    def get_permissions(self):
        if self.action in {"create", "destroy"}:
            return [IsTopAuthority()]
        return [IsActiveAuthenticated()]

    @extend_schema(
        tags=["Autorisation"],
        summary="Attribuer un rôle",
        request=UserRoleCreateSerializer,
        responses={201: UserRoleSerializer},
    )
    def create(self, request, *args, **kwargs):
        serializer = UserRoleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        grant, created = assign_role(
            data["user"],
            data["role_code"],
            actor=request.user,
            faculty=data.get("faculty"),
            department=data.get("department"),
            program=data.get("program"),
            expires_at=data.get("expires_at"),
            reason=data.get("reason", ""),
            request=request,
        )
        payload = UserRoleSerializer(grant).data
        payload["created"] = created
        return Response(
            payload,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        grant = self.get_object()
        if not grant.is_active:
            raise ValidationError("Cette attribution est déjà inactive.")
        revoke_role(
            grant,
            actor=request.user,
            reason=request.data.get("reason", "") if request.data else "",
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["Autorisation"],
        summary="Mes rôles",
        responses={200: UserRoleSerializer(many=True)},
    )
    @action(detail=False, methods=["get"], permission_classes=[IsActiveAuthenticated])
    def mine(self, request):
        grants = self.get_queryset().filter(user=request.user, is_active=True)
        return Response(UserRoleSerializer(grants, many=True).data)
