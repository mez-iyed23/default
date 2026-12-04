from django.urls import reverse
from rest_framework import serializers

from uploads.validators import validate_resource_file

from .models import ResourceVersion


class ResourceVersionSerializer(serializers.ModelSerializer):
    fichier_url = serializers.SerializerMethodField()
    apercu_url = serializers.SerializerMethodField()
    uploaded_by_nom = serializers.CharField(source="uploaded_by.username", read_only=True)

    class Meta:
        model = ResourceVersion
        fields = (
            "id",
            "resource",
            "version_number",
            "nom_original",
            "taille",
            "extension",
            "note_version",
            "fichier_url",
            "apercu_url",
            "uploaded_by_nom",
            "created_at",
        )

    def _url_protegee(self, obj):
        """URL de l'endpoint protégé, jamais l'URL MEDIA brute (R-03)."""
        if not obj.fichier:
            return None
        chemin = reverse(
            "resource-version-download",
            kwargs={"pk": obj.resource_id, "version_number": obj.version_number},
        )
        request = self.context.get("request")
        return request.build_absolute_uri(chemin) if request else chemin

    def get_fichier_url(self, obj):
        return self._url_protegee(obj)

    def get_apercu_url(self, obj):
        """Même endpoint protégé, ouvert en aperçu dans le navigateur (?inline=true)."""
        url = self._url_protegee(obj)
        return f"{url}?inline=true" if url else None


class ResourceVersionUploadSerializer(serializers.Serializer):
    """Valide le fichier d'une nouvelle version (mêmes règles R-01)."""

    fichier = serializers.FileField(validators=[validate_resource_file])
    note_version = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
