"""Administration Django des rôles."""

from django.contrib import admin

from .models import Role, UserRole


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("code", "label", "authority_level", "is_assignable")
    list_filter = ("is_assignable",)
    search_fields = ("code", "label")
    filter_horizontal = ("permissions",)
    ordering = ("-authority_level", "code")


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "scope_label", "is_active", "granted_at", "expires_at")
    list_filter = ("role", "is_active", "faculty", "department")
    search_fields = ("user__matricule", "user__last_name", "role__code")
    raw_id_fields = ("user", "granted_by")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(description="portée")
    def scope_label(self, obj):
        return obj.scope_label
