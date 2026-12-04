from django.contrib import admin

from .models import ResourceVersion


@admin.register(ResourceVersion)
class ResourceVersionAdmin(admin.ModelAdmin):
    list_display = ("resource", "version_number", "nom_original", "taille", "uploaded_by", "created_at")
    list_filter = ("extension",)
    search_fields = ("resource__titre", "nom_original")
    readonly_fields = ("created_at",)
