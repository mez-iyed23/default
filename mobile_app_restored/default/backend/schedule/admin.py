from django.contrib import admin

from .models import Room, ScheduleSession, TimetablePublication


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "building", "capacity", "kind", "faculty", "is_active")
    list_filter = ("kind", "is_active", "faculty")
    search_fields = ("code", "name", "building")


@admin.register(ScheduleSession)
class ScheduleSessionAdmin(admin.ModelAdmin):
    """Lecture seule : les regles (conflits, verrouillage) passent par l'API."""

    list_display = ("date", "start_time", "end_time", "module", "teacher", "room", "status", "is_makeup")
    list_filter = ("status", "session_type", "is_makeup", "semester")
    search_fields = ("module__name", "teacher__matricule", "room__code")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(TimetablePublication)
class TimetablePublicationAdmin(admin.ModelAdmin):
    list_display = ("semester", "program", "status", "published_count", "requested_by", "decided_at")
    list_filter = ("status",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
