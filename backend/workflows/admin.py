"""Administration Django des demandes de workflow."""

from django.contrib import admin

from .models import WorkflowRequest


@admin.register(WorkflowRequest)
class WorkflowRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "request_type", "title", "status", "submitted_by", "decided_by")
    list_filter = ("request_type", "status")
    search_fields = ("title", "description", "submitted_by__matricule")
    raw_id_fields = ("submitted_by", "decided_by")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-created_at",)
