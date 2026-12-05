"""Vues d'authentification et de gestion des comptes."""

from __future__ import annotations

from django.contrib.auth import authenticate, get_user_model, login as django_login, logout as django_logout
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.authtoken.models import Token

from audit.constants import AuditAction
from audit.services import log_event
from authorization.permissions import IsTopAuthority, RoleBasedAccess
from authorization.services import (
    assign_role,
    permissions_for,
    role_codes_for,
)
from core.exceptions import PermissionDeniedError, ValidationError

from .serializers import (
    LoginSerializer,
    PasswordChangeSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)

__all__ = [
    "ChangePasswordView",
    "CsrfView",
    "LoginView",
    "LogoutView",
    "MeView",
    "UserViewSet",
]

User = get_user_model()


def _display_name(user) -> str:
    return user.nom_complet


class LoginView(APIView):
    """Authentifie un utilisateur et retourne un jeton API."""

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_scope = "login"

    @extend_schema(
        tags=["Authentification"],
        summary="Connexion",
        request=LoginSerializer,
        responses={
            200: OpenApiResponse(description="Jeton et profil de l'utilisateur."),
            401: OpenApiResponse(description="Identifiants invalides."),
        },
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = authenticate(
            request,
            username=data["matricule"],
            password=data["password"],
        )
        if user is None:
            log_event(
                action=AuditAction.AUTH_LOGIN_FAILED,
                metadata={"matricule": User.normalize_matricule(data["matricule"])},
                request=request,
            )
            return Response(
                {
                    "error": {
                        "code": "not_authenticated",
                        "message": "Matricule ou mot de passe incorrect.",
                        "details": None,
                        "request_id": getattr(request, "request_id", ""),
                    }
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # Session Django (utile pour l'admin et l'API navigable) + jeton API.
        django_login(request, user)
        token, _ = Token.objects.get_or_create(user=user)
        user.last_login = timezone.now()
        user.save(update_fields=["last_login", "updated_at"])

        log_event(
            action=AuditAction.AUTH_LOGIN,
            actor=user,
            target=user,
            request=request,
        )

        return Response(
            {"token": token.key, "user": UserSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class CsrfView(APIView):
    """Pose le cookie ``csrftoken`` pour les clients en mode session.

    Le frontend (`frontend/src/services/api.js`) appelle cette route avant ses
    requêtes mutantes lorsque l'authentification se fait par session Django.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []

    @extend_schema(
        tags=["Authentification"],
        summary="Cookie CSRF",
        request=None,
        responses={200: OpenApiResponse(description="Cookie CSRF posé.")},
    )
    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class LogoutView(APIView):
    """Ferme la session et invalide le jeton d'API courant."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Authentification"],
        summary="Déconnexion",
        request=None,
        responses={204: OpenApiResponse(description="Déconnecté.")},
    )
    def post(self, request):
        user = request.user
        Token.objects.filter(user=user).delete()
        log_event(action=AuditAction.AUTH_LOGOUT, actor=user, target=user, request=request)
        django_logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """Profil de l'utilisateur authentifié."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Authentification"],
        summary="Profil courant",
        responses={200: UserSerializer},
    )
    def get(self, request):
        user = request.user
        return Response(
            {
                "user": UserSerializer(user).data,
                "roles": sorted(role_codes_for(user)),
                "permissions": sorted(permissions_for(user)),
            }
        )

    @extend_schema(
        tags=["Authentification"],
        summary="Mettre à jour son profil",
        request=UserUpdateSerializer,
        responses={200: UserSerializer},
    )
    def patch(self, request):
        # Un utilisateur ne peut pas modifier son propre statut d'activation.
        payload = {
            key: value
            for key, value in request.data.items()
            if key in {"first_name", "last_name", "email"}
        }
        serializer = UserUpdateSerializer(
            request.user, data=payload, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    """Change le mot de passe de l'utilisateur authentifié."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "password_change"

    @extend_schema(
        tags=["Authentification"],
        summary="Changer son mot de passe",
        request=PasswordChangeSerializer,
        responses={204: OpenApiResponse(description="Mot de passe modifié.")},
    )
    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        # Tous les jetons existants sont invalidés : un nouveau est émis.
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        log_event(
            action=AuditAction.AUTH_PASSWORD_CHANGED,
            actor=user,
            target=user,
            request=request,
        )
        return Response({"token": token.key}, status=status.HTTP_200_OK)


class UserViewSet(viewsets.ModelViewSet):
    """Gestion des comptes.

    * lecture : administration (N1/N2/N3) et personnel ``is_staff`` ;
    * création / modification / désactivation : autorité supérieure (N3).
    """

    queryset = User.objects.all().order_by("last_name", "first_name")
    permission_classes = [RoleBasedAccess]
    read_roles = ("N1", "N2", "N3", "A3")
    write_roles = ("N3",)
    search_fields = ["matricule", "first_name", "last_name", "email"]
    ordering_fields = ["last_name", "first_name", "matricule", "created_at"]
    filterset_fields: list = []

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        if self.action in {"update", "partial_update"}:
            return UserUpdateSerializer
        return UserSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        role = self.request.query_params.get("role")
        if role:
            queryset = queryset.filter(
                role_grants__role__code=role.upper(),
                role_grants__is_active=True,
            ).distinct()
        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() in {"1", "true", "oui"})
        return queryset.prefetch_related("role_grants__role")

    def perform_create(self, serializer):  # pragma: no cover - remplacé par create()
        raise NotImplementedError

    def create(self, request, *args, **kwargs):
        """Crée un compte et retourne sa représentation complète.

        L'implémentation explicite évite de sérialiser un serializer d'écriture
        (dont certains champs n'existent pas sur le modèle).
        """
        serializer = UserCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        role_codes = data.pop("role_codes", [])
        password = data.pop("password")

        with transaction.atomic():
            user = User.objects.create_user(
                password=password, source=User.Source.ADMIN, **data
            )
            for code in role_codes:
                from authorization.models import Role

                role = Role.objects.filter(code=code).first()
                if role is not None:
                    assign_role(user, role, actor=request.user, request=request)

        log_event(
            action=AuditAction.USER_CREATED,
            actor=request.user,
            target=user,
            after={"matricule": user.matricule, "role_codes": role_codes},
            request=request,
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        before = {
            "first_name": serializer.instance.first_name,
            "last_name": serializer.instance.last_name,
            "email": serializer.instance.email,
            "is_active": serializer.instance.is_active,
        }
        user = serializer.save()
        log_event(
            action=AuditAction.USER_UPDATED,
            actor=self.request.user,
            target=user,
            before=before,
            after={
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email": user.email,
                "is_active": user.is_active,
            },
            request=self.request,
        )

    def destroy(self, request, *args, **kwargs):
        """Désactive un compte au lieu de le supprimer.

        La suppression physique casserait l'audit et l'historique académique ;
        la désactivation conserve la traçabilité.
        """
        user = self.get_object()
        if user.pk == request.user.pk:
            raise ValidationError("Vous ne pouvez pas désactiver votre propre compte.")
        before = {"is_active": user.is_active}
        user.is_active = False
        user.save(update_fields=["is_active", "updated_at"])
        Token.objects.filter(user=user).delete()
        log_event(
            action=AuditAction.USER_DEACTIVATED,
            actor=request.user,
            target=user,
            before=before,
            after={"is_active": False},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["Authentification"],
        summary="Rôles d'un utilisateur",
        responses={200: OpenApiResponse(description="Rôles actifs.")},
    )
    @action(detail=True, methods=["get"], permission_classes=[IsTopAuthority])
    def roles(self, request, pk=None):
        from authorization.serializers import UserRoleSerializer

        user = self.get_object()
        grants = user.role_grants.select_related("role").filter(is_active=True)
        return Response(UserRoleSerializer(grants, many=True).data)
