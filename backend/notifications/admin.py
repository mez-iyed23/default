"""Administration Django des notifications."""

from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("created_at", "recipient", "level", "category", "title", "read_at")
    list_filter = ("level", "category", "read_at")
    search_fields = ("title", "message", "recipient__matricule")
    raw_id_fields = ("recipient",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-created_at",)
