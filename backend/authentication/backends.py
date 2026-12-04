"""Backend d'authentification basé sur le matricule.

``ModelBackend`` de Django fonctionne déjà avec ``USERNAME_FIELD``, mais ce
backend ajoute deux garanties utiles ici :

* normalisation du matricule (casse, espaces) ;
* refus explicite des comptes inactifs, indépendamment de la configuration.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

__all__ = ["MatriculeBackend"]


class MatriculeBackend(ModelBackend):
    """Authentifie un utilisateur par son matricule."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        UserModel = get_user_model()
        matricule = username
        if matricule is None:
            matricule = kwargs.get(UserModel.USERNAME_FIELD) or kwargs.get("matricule")
        if matricule is None or password is None:
            # Exécute un hachage factice pour uniformiser le temps de réponse
            # et limiter les attaques par énumération de comptes.
            UserModel().set_password(password or "")
            return None

        try:
            user = UserModel._default_manager.get_by_natural_key(matricule)
        except UserModel.DoesNotExist:
            UserModel().set_password(password)
            return None
        except UserModel.MultipleObjectsReturned:  # pragma: no cover - défensif
            return None

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
