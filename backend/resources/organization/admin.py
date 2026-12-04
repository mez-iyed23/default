from django.contrib import admin

from .models import Module, Niveau, ResourceCategory, Specialite


@admin.register(Specialite)
class SpecialiteAdmin(admin.ModelAdmin):
    list_display = ("code", "nom")
    search_fields = ("code", "nom")


@admin.register(Niveau)
class NiveauAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "specialite")
    list_filter = ("specialite",)
    search_fields = ("code", "nom")


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "niveau")
    list_filter = ("niveau__specialite",)
    search_fields = ("code", "nom")


@admin.register(ResourceCategory)
class ResourceCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "nom")
    search_fields = ("code", "nom")
