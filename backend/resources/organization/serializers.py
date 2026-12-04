from rest_framework import serializers

from .models import Module, Niveau, ResourceCategory, Specialite


class SpecialiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Specialite
        fields = ("id", "code", "nom", "description")


class NiveauSerializer(serializers.ModelSerializer):
    specialite_nom = serializers.CharField(source="specialite.nom", read_only=True)
    specialite_code = serializers.CharField(source="specialite.code", read_only=True)

    class Meta:
        model = Niveau
        fields = ("id", "code", "nom", "specialite", "specialite_code", "specialite_nom")


class ModuleSerializer(serializers.ModelSerializer):
    niveau_code = serializers.CharField(source="niveau.code", read_only=True)
    specialite_code = serializers.CharField(source="niveau.specialite.code", read_only=True)

    class Meta:
        model = Module
        fields = (
            "id",
            "code",
            "nom",
            "description",
            "niveau",
            "niveau_code",
            "specialite_code",
        )


class ResourceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourceCategory
        fields = ("id", "code", "nom", "description")
