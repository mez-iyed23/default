"""Administration Django de la structure académique."""

from django.contrib import admin

from .models import (
    AcademicYear,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    StudentEnrollment,
    TeachingAssignment,
    TeachingUnit,
)


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active")
    search_fields = ("code", "name")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "faculty", "is_active")
    list_filter = ("faculty", "is_active")
    search_fields = ("code", "name")


@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "department", "degree", "duration_years")
    list_filter = ("degree", "department")
    search_fields = ("code", "name")


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("label", "start_date", "end_date", "is_current")
    list_filter = ("is_current",)
    search_fields = ("label",)


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("__str__", "program", "academic_year", "number", "start_date", "end_date")
    list_filter = ("academic_year", "program")
    ordering = ("program__code", "number")


@admin.register(TeachingUnit)
class TeachingUnitAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "program", "semester", "credits")
    list_filter = ("program",)
    search_fields = ("code", "name")


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "teaching_unit", "kind", "credits", "is_active")
    list_filter = ("kind", "is_active", "teaching_unit__program")
    search_fields = ("code", "name")


@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "program", "academic_year", "level", "status")
    list_filter = ("academic_year", "program", "status")
    raw_id_fields = ("student",)
    search_fields = ("student__matricule", "student__last_name")


@admin.register(TeachingAssignment)
class TeachingAssignmentAdmin(admin.ModelAdmin):
    list_display = ("teacher", "module", "academic_year", "responsibility")
    list_filter = ("academic_year", "responsibility")
    raw_id_fields = ("teacher",)
    search_fields = ("teacher__matricule", "module__code", "module__name")
