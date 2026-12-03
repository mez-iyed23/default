"""Serializers d'authentification et de gestion des comptes."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from core.serializers import StandardModelSerializer

__all__ = [
    "LoginSerializer",
    "PasswordChangeSerializer",
    "UserCreateSerializer",
    "UserSerializer",
    "UserSummarySerializer",
    "UserUpdateSerializer",
]

User = get_user_model()


class UserSummarySerializer(StandardModelSerializer):
    """Représentation minimale d'un utilisateur (références croisées)."""

    nom_complet = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "matricule", "nom_complet", "first_name", "last_name"]
        read_only_fields = fields


class UserSerializer(StandardModelSerializer):
    """Représentation complète d'un compte, rôles inclus."""

    nom_complet = serializers.CharField(read_only=True)
    roles = serializers.SerializerMethodField()
    role_codes = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "matricule",
            "email",
            "first_name",
            "last_name",
            "nom_complet",
            "is_active",
            "is_staff",
            "is_superuser",
            "source",
            "progres_id",
            "last_synced_at",
            "last_login",
            "created_at",
            "updated_at",
            "roles",
            "role_codes",
        ]
        read_only_fields = fields

    def get_roles(self, obj) -> list[dict]:
        grants = getattr(obj, "prefetched_grants", None)
        if grants is None:
            from authorization.services import active_grants

            grants = active_grants(obj)
        return [
            {
                "grant_id": grant.pk,
                "code": grant.role.code,
                "label": grant.role.label,
                "scope": grant.scope_label,
            }
            for grant in grants
        ]

    def get_role_codes(self, obj) -> list[str]:
        return sorted({role["code"] for role in self.get_roles(obj)})


class UserCreateSerializer(serializers.Serializer):
    """Crée un compte (l'administration enregistre les enseignants)."""

    matricule = serializers.CharField(max_length=32)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    is_staff = serializers.BooleanField(default=False)
    role_codes = serializers.ListField(
        child=serializers.CharField(max_length=4), required=False, default=list
    )

    def validate_matricule(self, value: str) -> str:
        normalized = User.normalize_matricule(value)
        if User.objects.filter(matricule__iexact=normalized).exists():
            raise serializers.ValidationError("Ce matricule est déjà utilisé.")
        return normalized

    def validate_email(self, value):
        if not value:
            return None
        lowered = value.strip().lower()
        if User.objects.filter(email__iexact=lowered).exists():
            raise serializers.ValidationError("Cette adresse e-mail est déjà utilisée.")
        return lowered

    def validate_password(self, value: str) -> str:
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def validate_role_codes(self, value: list[str]) -> list[str]:
        if not value:
            return []
        from authorization.models import Role

        codes = {code.upper().strip() for code in value if code.strip()}
        known = set(Role.objects.filter(code__in=codes).values_list("code", flat=True))
        unknown = sorted(codes - known)
        if unknown:
            raise serializers.ValidationError(
                f"Rôle(s) inconnu(s) : {', '.join(unknown)}."
            )
        return sorted(codes)


class UserUpdateSerializer(serializers.ModelSerializer):
    """Mise à jour des informations d'identité d'un compte."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "is_active"]
        extra_kwargs = {"email": {"required": False, "allow_null": True}}

    def validate_email(self, value):
        if not value:
            return None
        lowered = value.strip().lower()
        qs = User.objects.filter(email__iexact=lowered)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Cette adresse e-mail est déjà utilisée.")
        return lowered


class LoginSerializer(serializers.Serializer):
    """Identifiants de connexion."""

    matricule = serializers.CharField(max_length=32)
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class PasswordChangeSerializer(serializers.Serializer):
    """Changement de mot de passe par l'utilisateur lui-même."""

    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value: str) -> str:
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate(self, attrs):
        if attrs["current_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "Le nouveau mot de passe doit être différent."}
            )
        try:
            validate_password(attrs["new_password"], self.context["request"].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)}) from exc
        return attrs
