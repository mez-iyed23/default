"""Utilitaires partagés par les tests du socle P1."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from authorization.services import assign_role

__all__ = ["P1APITestCase"]

User = get_user_model()

DEFAULT_PASSWORD = "MotDePasse!2026"


class P1APITestCase(APITestCase):
    """Base de test : création d'utilisateurs avec rôles et authentification."""

    password = DEFAULT_PASSWORD

    def make_user(self, matricule: str, roles=(), *, password: str | None = None, **extra):
        """Crée un utilisateur et lui attribue des rôles (côté système)."""
        user = User.objects.create_user(
            matricule=matricule,
            password=password or self.password,
            first_name=extra.pop("first_name", "Test"),
            last_name=extra.pop("last_name", matricule),
            **extra,
        )
        for code in roles:
            assign_role(user, code, actor=None, reason="Fixture de test")
        return user

    def authenticate(self, user):
        """Authentifie le client de test avec un jeton API."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        return token

    def logout_client(self):
        self.client.credentials()
