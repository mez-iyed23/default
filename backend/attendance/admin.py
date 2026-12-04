"""Administration Django du module presences."""
from django.contrib import admin

from .models import (
    AbsenceCounter,
    AttendanceAlert,
    AttendanceRecord,
    AttendanceSession,
    ExclusionCase,
    Justification,
    ProgresSync,
)


class AttendanceRecordInline(admin.TabularInline):
    model = AttendanceRecord
    extra = 0
    readonly_fields = ("marked_at", "created_at")
    fields = (
        "student",
        "matricule",
        "student_name",
        "status",
        "method",
        "absence_state",
        "marked_at",
        "created_at",
    )


@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "module",
        "program",
        "level",
        "slot",
        "teacher",
        "status",
        "session_date",
    )
    list_filter = ("status", "method", "session_date", "academic_year")
    search_fields = ("module__code", "module__name", "program__code", "teacher__matricule")
    list_select_related = ("module", "program", "academic_year", "teacher")
    inlines = [AttendanceRecordInline]


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "matricule",
        "student_name",
        "status",
        "absence_state",
        "method",
        "marked_at",
    )
    list_filter = ("status", "absence_state", "method")
    search_fields = ("matricule", "student_name", "student__matricule")
    list_select_related = ("student", "attendance_session")


@admin.register(Justification)
class JustificationAdmin(admin.ModelAdmin):
    list_display = ("id", "student", "status", "submitted_at", "deadline_at", "decided_by")
    list_filter = ("status",)
    search_fields = ("student__matricule", "reason")
    list_select_related = ("student", "decided_by")


@admin.register(AbsenceCounter)
class AbsenceCounterAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "module",
        "total_sessions",
        "present_count",
        "justified_count",
        "unjustified_count",
        "pending_count",
        "attendance_rate",
    )
    list_filter = ("module",)
    search_fields = ("student__matricule",)
    list_select_related = ("student", "module", "program")


@admin.register(AttendanceAlert)
class AttendanceAlertAdmin(admin.ModelAdmin):
    list_display = ("student", "module", "level", "audience", "created_at", "delivered")
    list_filter = ("level", "audience", "delivered")
    search_fields = ("student__matricule", "module__code")
    list_select_related = ("student", "module")


@admin.register(ExclusionCase)
class ExclusionCaseAdmin(admin.ModelAdmin):
    list_display = ("reference", "student", "module", "status", "proposed_by", "decided_by")
    list_filter = ("status",)
    search_fields = ("reference", "student__matricule")
    list_select_related = ("student", "module", "proposed_by", "decided_by")


@admin.register(ProgresSync)
class ProgresSyncAdmin(admin.ModelAdmin):
    list_display = ("idempotency_key", "status", "attempts", "sent_at", "last_error")
    list_filter = ("status",)
