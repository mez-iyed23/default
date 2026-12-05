from django.contrib import admin

from .models import Enrollment, ModuleGroup


@admin.register(ModuleGroup)
class ModuleGroupAdmin(admin.ModelAdmin):
    list_display = ("nom", "module")
    list_filter = ("module__teaching_unit__program",)
    search_fields = ("nom", "module__code")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("etudiant", "groupe")
    search_fields = ("etudiant__matricule", "groupe__nom")
