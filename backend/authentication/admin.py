"""Administration Django des comptes."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin minimal adapté au matricule comme identifiant."""

    ordering = ("matricule",)
    list_display = ("matricule", "nom_complet", "email", "source", "is_active", "is_staff")
    list_filter = ("is_active", "is_staff", "source")
    search_fields = ("matricule", "first_name", "last_name", "email")
    readonly_fields = ("created_at", "updated_at", "last_login", "last_synced_at")

    fieldsets = (
        (None, {"fields": ("matricule", "password")}),
        ("Identité", {"fields": ("first_name", "last_name", "email", "progres_id", "source")}),
        (
            "Permissions",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Suivi", {"fields": ("last_login", "last_synced_at", "created_at", "updated_at")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "matricule",
                    "first_name",
                    "last_name",
                    "email",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )
