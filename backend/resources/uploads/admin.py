from django.contrib import admin

from .models import Resource


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ("titre", "module", "categorie", "uploaded_by", "created_at")
    list_filter = ("categorie", "module")
    search_fields = ("titre", "description")
