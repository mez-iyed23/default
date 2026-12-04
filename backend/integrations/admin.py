"""Administration Django du journal d'intégration (lecture seule)."""

from django.contrib import admin

from .models import IntegrationLog


@admin.register(IntegrationLog)
class IntegrationLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "provider", "operation", "status", "http_status", "latency_ms")
    list_filter = ("provider", "status", "operation")
    search_fields = ("operation", "external_id", "error_message", "correlation_id")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)

    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in IntegrationLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
