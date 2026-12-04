"""Serializers d'autorisation."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework import serializers

from academic_structure.models import Department, Faculty, Program
from core.serializers import StandardModelSerializer

from .models import Role, UserRole

__all__ = ["RoleSerializer", "UserRoleCreateSerializer", "UserRoleSerializer"]

User = get_user_model()


class RoleSerializer(StandardModelSerializer):
    """Référentiel des rôles."""

    permissions = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = [
            "id",
            "code",
            "label",
            "description",
            "authority_level",
            "is_assignable",
            "permissions",
        ]
        read_only_fields = fields

    def get_permissions(self, obj) -> list[str]:
        return sorted(
            f"{perm.content_type.app_label}.{perm.codename}"
            for perm in obj.permissions.select_related("content_type")
        )


class UserRoleSerializer(StandardModelSerializer):
    """Attribution de rôle (lecture)."""

    role = RoleSerializer(read_only=True)
    user = serializers.SerializerMethodField()
    scope_label = serializers.CharField(read_only=True)
    scope_type = serializers.CharField(read_only=True)
    granted_by = serializers.SerializerMethodField()

    class Meta:
        model = UserRole
        fields = [
            "id",
            "user",
            "role",
            "faculty",
            "department",
            "program",
            "scope_type",
            "scope_label",
            "is_active",
            "granted_at",
            "expires_at",
            "granted_by",
            "reason",
            "created_at",
        ]
        read_only_fields = fields

    def get_user(self, obj) -> dict:
        return {
            "id": obj.user_id,
            "matricule": obj.user.matricule,
            "nom_complet": obj.user.nom_complet,
        }

    def get_granted_by(self, obj) -> dict | None:
        if obj.granted_by is None:
            return None
        return {
            "id": obj.granted_by_id,
            "matricule": obj.granted_by.matricule,
            "nom_complet": obj.granted_by.nom_complet,
        }


class UserRoleCreateSerializer(serializers.Serializer):
    """Attribution d'un rôle (écriture)."""

    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    role_code = serializers.CharField(max_length=4)
    faculty = serializers.PrimaryKeyRelatedField(
        queryset=Faculty.objects.all(), required=False, allow_null=True
    )
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True
    )
    program = serializers.PrimaryKeyRelatedField(
        queryset=Program.objects.all(), required=False, allow_null=True
    )
    expires_at = serializers.DateTimeField(required=False, allow_null=True)
    reason = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_role_code(self, value: str) -> str:
        code = value.strip().upper()
        if not Role.objects.filter(code=code).exists():
            raise serializers.ValidationError(f"Rôle inconnu : {value}.")
        return code

    def validate(self, attrs):
        from .services import _validate_scope  # noqa: PLC0415 - usage local

        _validate_scope(
            faculty=attrs.get("faculty"),
            department=attrs.get("department"),
            program=attrs.get("program"),
        )
        return attrs
