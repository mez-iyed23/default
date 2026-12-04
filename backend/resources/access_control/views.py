"""Authentification et profil : contrat attendu par le frontend P4.

``POST /api/v1/auth/login/`` renvoie un jeton DRF (et ouvre aussi une session),
``GET /api/v1/auth/me/`` expose le profil et ses rôles, ``POST /api/v1/auth/logout/``
invalide le jeton. Les rôles sont toujours lus côté serveur : le client ne fait
que les afficher.
"""

from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Role, UserRole
from .permissions import role_principal, roles_utilisateur


def profil(user) -> dict:
    return {
        "id": user.pk,
        "username": user.username,
        "nom_complet": user.get_full_name() or user.username,
        "email": user.email,
        "roles": sorted(roles_utilisateur(user)),
        "role_principal": role_principal(user),
        "is_staff": user.is_staff,
    }


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        identifiant = str(request.data.get("username", "")).strip()
        mot_de_passe = str(request.data.get("password", ""))
        if not identifiant or not mot_de_passe:
            return Response(
                {"detail": "Identifiant et mot de passe obligatoires."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = authenticate(request, username=identifiant, password=mot_de_passe)
        if user is None:
            return Response(
                {"detail": "Identifiants invalides."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        login(request, user)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "utilisateur": profil(user)})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"utilisateur": profil(request.user), **profil(request.user)})


class CsrfView(APIView):
    """Pose le cookie ``csrftoken`` attendu avant une requête par session."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class LogoutView(APIView):
    """Invalide le jeton DRF et ferme la session ouverte.

    L'authentification par jeton doit être acceptée : la limiter à
    ``SessionAuthentication`` renvoyait 403 aux clients qui s'étaient
    connectés via ``/auth/login/`` avec en-tête ``Authorization``.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        logout(request._request if hasattr(request, "_request") else request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoleChoiceView(APIView):
    """Liste des profils disponibles (filtres d'interface)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([{"code": code, "libelle": libelle} for code, libelle in Role.choices])


__all__ = [
    "CsrfView",
    "LoginView",
    "LogoutView",
    "MeView",
    "RoleChoiceView",
    "UserRole",
    "profil",
]
