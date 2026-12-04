from rest_framework import serializers

from .models import ResourceCategory


class ResourceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourceCategory
        fields = ("id", "code", "nom", "description")
