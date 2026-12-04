"""Historique des versions d'une ressource (R-04) avec contrôle d'accès (R-03)."""

import mimetypes

from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from access_control.permissions import (
    verifier_consultation_module,
    verifier_depot_module,
    verifier_publication,
    verifier_statistiques_module,
)
from uploads.models import Resource

from .models import ResourceConsultation, ResourceVersion
from .serializers import ResourceVersionSerializer, ResourceVersionUploadSerializer
from .services import creer_version
from .stats import statistiques_ressource


class ResourceVersionListCreateView(APIView):
    """GET : historique complet. POST : dépôt d'une nouvelle version."""

    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        resource = get_object_or_404(Resource.objects.select_related("module"), pk=pk)
        verifier_consultation_module(request.user, resource.module)
        verifier_publication(request.user, resource)  # 403 si publication planifiée

        versions = resource.versions.select_related("uploaded_by")
        return Response(
            ResourceVersionSerializer(
                versions, many=True, context={"request": request}
            ).data
        )

    def post(self, request, pk):
        resource = get_object_or_404(Resource.objects.select_related("module"), pk=pk)
        verifier_depot_module(request.user, resource.module)  # 403 pour un étudiant (A1)
        verifier_publication(request.user, resource)  # 403 si publication planifiée

        serializer = ResourceVersionUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data

        version = creer_version(
            resource,
            donnees["fichier"],
            request.user,
            note_version=donnees.get("note_version", ""),
        )
        return Response(
            ResourceVersionSerializer(version, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class ResourceVersionDownloadView(APIView):
    """Téléchargement authentifié d'une version, avec le même contrôle R-03.

    Le fichier n'est jamais exposé via MEDIA_URL : un étudiant non inscrit au
    module reçoit un 403 même s'il connaît l'identifiant de la version.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk, version_number):
        version = get_object_or_404(
            ResourceVersion.objects.select_related("resource__module"),
            resource_id=pk,
            version_number=version_number,
        )
        # Même règle que la consultation : 403 si A1 non inscrit au module.
        verifier_consultation_module(request.user, version.resource.module)
        verifier_publication(request.user, version.resource)  # 403 si non publiée

        if not version.fichier:
            raise Http404("Fichier introuvable.")

        stockage = version.fichier.storage
        if not stockage.exists(version.fichier.name):
            raise Http404("Fichier introuvable sur le stockage.")

        # R-05 : l'utilisateur est autorisé, on enregistre la consultation.
        ResourceConsultation.objects.create(
            resource=version.resource,
            version=version,
            user=request.user,
        )

        content_type = (
            mimetypes.guess_type(version.nom_original)[0] or "application/octet-stream"
        )
        # ?inline=true : aperçu dans le navigateur, toujours via le même endpoint protégé.
        inline = str(request.query_params.get("inline", "")).strip().lower() in {
            "true",
            "1",
        }
        reponse = FileResponse(
            stockage.open(version.fichier.name, "rb"),
            as_attachment=not inline,
            filename=version.nom_original,
            content_type=content_type,
        )
        reponse["Cache-Control"] = "private, no-store"
        return reponse


class ResourceStatsView(APIView):
    """R-05 : statistiques de consultation, réservées aux enseignants (A2)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        resource = get_object_or_404(Resource.objects.select_related("module"), pk=pk)
        verifier_statistiques_module(request.user, resource.module)  # 403 pour un A1
        return Response(statistiques_ressource(resource))
