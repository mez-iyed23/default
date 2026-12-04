"""Administration Django du journal d'audit, en lecture seule."""

from django.contrib import admin

from .models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor_matricule", "target_type", "target_repr")
    list_filter = ("action", "target_type")
    search_fields = ("action", "actor_matricule", "target_repr", "request_id")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in AuditEvent._meta.fields]

    def has_add_permission(self, request):
        # Le journal s'écrit uniquement via le service d'audit.
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
