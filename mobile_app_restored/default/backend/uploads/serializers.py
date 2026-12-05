from rest_framework import serializers

from academic_structure.models import Module

from organization.models import ResourceCategory

from .models import Resource
from .validators import validate_resource_file


class ResourceSerializer(serializers.ModelSerializer):
    module_code = serializers.CharField(source="module.code", read_only=True)
    module_nom = serializers.CharField(source="module.name", read_only=True)
    categorie_code = serializers.CharField(source="categorie.code", read_only=True)
    categorie_nom = serializers.CharField(source="categorie.nom", read_only=True)
    uploaded_by_nom = serializers.CharField(source="uploaded_by.username", read_only=True)
    version_actuelle = serializers.SerializerMethodField()
    nombre_versions = serializers.IntegerField(read_only=True)
    est_publie = serializers.BooleanField(read_only=True)
    statistiques = serializers.SerializerMethodField()

    class Meta:
        model = Resource
        fields = (
            "id",
            "titre",
            "description",
            "module",
            "module_code",
            "module_nom",
            "categorie",
            "categorie_code",
            "categorie_nom",
            "uploaded_by_nom",
            "est_epingle",
            "disponible_a_partir_de",
            "est_publie",
            "version_actuelle",
            "nombre_versions",
            "statistiques",
            "created_at",
            "updated_at",
        )

    def to_representation(self, instance):
        """R-05 : les statistiques ne sont exposées qu'aux enseignants (A2)."""
        donnees = super().to_representation(instance)
        if donnees.get("statistiques") is None:
            donnees.pop("statistiques", None)
        return donnees

    def get_statistiques(self, obj):
        # Le rôle est résolu une seule fois par vue et passé dans le contexte.
        if not self.context.get("afficher_statistiques"):
            return None

        # Sur une liste, les statistiques sont précalculées en une fois (pas de N+1).
        precalculees = self.context.get("statistiques")
        if precalculees is not None:
            return precalculees.get(obj.pk)

        from versioning.stats import statistiques_ressource

        return statistiques_ressource(obj)

    def get_version_actuelle(self, obj):
        version = obj.version_actuelle
        if version is None:
            return None
        from versioning.serializers import ResourceVersionSerializer

        return ResourceVersionSerializer(version, context=self.context).data


class ResourceUploadSerializer(serializers.Serializer):
    """Valide la fiche et le fichier d'un premier dépôt (R-01)."""

    titre = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    module = serializers.PrimaryKeyRelatedField(queryset=Module.objects.all())
    categorie = serializers.PrimaryKeyRelatedField(queryset=ResourceCategory.objects.all())
    fichier = serializers.FileField(validators=[validate_resource_file])
    est_epingle = serializers.BooleanField(required=False, default=False)
    disponible_a_partir_de = serializers.DateTimeField(
        required=False, allow_null=True, default=None
    )
    note_version = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )


class ResourceEpinglageSerializer(serializers.Serializer):
    """Corps optionnel de l'épinglage : sans valeur, l'état est simplement inversé."""

    est_epingle = serializers.BooleanField(required=False)
