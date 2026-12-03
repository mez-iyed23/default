from django.contrib import admin

from .models import Enrollment, ModuleGroup, UserRole


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)
    search_fields = ("user__username",)


@admin.register(ModuleGroup)
class ModuleGroupAdmin(admin.ModelAdmin):
    list_display = ("nom", "module")
    list_filter = ("module__niveau",)
    search_fields = ("nom", "module__code")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("etudiant", "groupe")
    search_fields = ("etudiant__username", "groupe__nom")
