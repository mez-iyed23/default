"""Classes de permission réutilisables.

Elles centralisent les décisions d'accès pour que les modules métier n'aient
qu'à déclarer les rôles attendus, par exemple ::

    class ModuleViewSet(viewsets.ModelViewSet):
        permission_classes = [RoleBasedAccess]
        read_roles = ()
        write_roles = ("N1", "N2", "N3")
"""

from __future__ import annotations

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .services import has_any_role

__all__ = [
    "HasAnyRole",
    "IsActiveAuthenticated",
    "IsOwnerOrTopAuthority",
    "IsStaffOrTopAuthority",
    "IsTopAuthority",
    "RoleBasedAccess",
]


class IsActiveAuthenticated(BasePermission):
    """Utilisateur authentifié **et** actif."""

    message = "Compte inactif ou non authentifié."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_active)


class HasAnyRole(IsActiveAuthenticated):
    """Exige au moins un des rôles listés sur la vue ou la classe."""

    message = "Votre rôle ne permet pas cette action."

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        required = getattr(view, "required_roles", None)
        if required is None:
            required = getattr(self, "required_roles", ())
        if not required:
            return True
        return has_any_role(request.user, tuple(required))


class IsTopAuthority(IsActiveAuthenticated):
    """Réservé à l'autorité supérieure (N3) ou au superutilisateur."""

    message = "Action réservée à l'autorité supérieure (N3)."

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        user = request.user
        return bool(user.is_superuser or has_any_role(user, ("N3",)))


class IsStaffOrTopAuthority(IsActiveAuthenticated):
    """Personnel ``is_staff`` ou autorité supérieure."""

    message = "Accès réservé au personnel administratif."

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        user = request.user
        return bool(user.is_staff or user.is_superuser or has_any_role(user, ("N3",)))


class RoleBasedAccess(IsActiveAuthenticated):
    """Lecture / écriture pilotées par les attributs de la vue.

    * ``read_roles`` : rôles autorisés en lecture. Absent ou vide = tout
      utilisateur authentifié (la vue doit alors filtrer son queryset).
    * ``write_roles`` : rôles autorisés en écriture. Vide = écriture interdite
      à tous sauf au superutilisateur.
    """

    message = "Votre rôle ne permet pas cette action."

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        user = request.user
        if user.is_superuser:
            return True

        if request.method in SAFE_METHODS:
            read_roles = getattr(view, "read_roles", None)
            if not read_roles:
                return True
            return has_any_role(user, tuple(read_roles))

        write_roles = getattr(view, "write_roles", ())
        if not write_roles:
            return False
        return has_any_role(user, tuple(write_roles))


class IsOwnerOrTopAuthority(BasePermission):
    """Objet possédé par l'utilisateur, ou accès autorité supérieure."""

    message = "Vous ne pouvez accéder qu'à vos propres données."
    owner_field = "user"

    def has_object_permission(self, request, view, obj) -> bool:
        user = request.user
        if user.is_superuser or has_any_role(user, ("N3",)):
            return True
        owner = getattr(obj, getattr(view, "owner_field", self.owner_field), None)
        return owner == user
