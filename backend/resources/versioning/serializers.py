from rest_framework import serializers

from uploads.validators import validate_resource_file

from .models import ResourceVersion


class ResourceVersionSerializer(serializers.ModelSerializer):
    fichier_url = serializers.SerializerMethodField()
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
            "fichier_url",
            "uploaded_by_nom",
            "created_at",
        )

    def get_fichier_url(self, obj):
        if not obj.fichier:
            return None
        url = obj.fichier.url
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class ResourceVersionUploadSerializer(serializers.Serializer):
    """Valide le fichier d'une nouvelle version (mêmes règles R-01)."""

    fichier = serializers.FileField(validators=[validate_resource_file])
