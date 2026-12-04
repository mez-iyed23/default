"""Consultation de la taxonomie pédagogique (lecture seule)."""

from rest_framework import viewsets

from .models import Module, Niveau, ResourceCategory, Specialite
from .serializers import (
    ModuleSerializer,
    NiveauSerializer,
    ResourceCategorySerializer,
    SpecialiteSerializer,
)


class SpecialiteViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Specialite.objects.all()
    serializer_class = SpecialiteSerializer


class NiveauViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Niveau.objects.select_related("specialite").all()
    serializer_class = NiveauSerializer


class ModuleViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Module.objects.select_related("niveau", "niveau__specialite").all()
    serializer_class = ModuleSerializer


class ResourceCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ResourceCategory.objects.all()
    serializer_class = ResourceCategorySerializer
