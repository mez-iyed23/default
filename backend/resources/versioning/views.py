"""Historique des versions d'une ressource (R-04) avec contrôle d'accès (R-03)."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from access_control.permissions import verifier_consultation_module, verifier_depot_module
from uploads.models import Resource

from .serializers import ResourceVersionSerializer, ResourceVersionUploadSerializer
from .services import creer_version


class ResourceVersionListCreateView(APIView):
    """GET : historique complet. POST : dépôt d'une nouvelle version."""

    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        resource = get_object_or_404(Resource.objects.select_related("module"), pk=pk)
        verifier_consultation_module(request.user, resource.module)

        versions = resource.versions.select_related("uploaded_by")
        return Response(
            ResourceVersionSerializer(
                versions, many=True, context={"request": request}
            ).data
        )

    def post(self, request, pk):
        resource = get_object_or_404(Resource.objects.select_related("module"), pk=pk)
        verifier_depot_module(request.user, resource.module)  # 403 pour un étudiant (A1)

        serializer = ResourceVersionUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        version = creer_version(resource, serializer.validated_data["fichier"], request.user)
        return Response(
            ResourceVersionSerializer(version, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
