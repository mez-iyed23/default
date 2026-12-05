"""Consultation de la taxonomie des ressources (lecture seule)."""

from rest_framework import viewsets

from .models import ResourceCategory
from .serializers import ResourceCategorySerializer


class ResourceCategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ResourceCategory.objects.all()
    serializer_class = ResourceCategorySerializer
    pagination_class = None
