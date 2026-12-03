"""Dépôt et consultation des ressources (R-01, R-03)."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from access_control.permissions import (
    est_enseignant_ou_staff,
    verifier_consultation_module,
    verifier_depot_module,
)
from organization.models import Module
from versioning.services import creer_version
from versioning.stats import statistiques_pour_ressources

from .models import Resource
from .serializers import ResourceSerializer, ResourceUploadSerializer


def contexte_ressource(request, ressources=None) -> dict:
    """Contexte de sérialisation : rôle calculé une fois, statistiques groupées (R-05)."""
    contexte = {
        "request": request,
        "afficher_statistiques": est_enseignant_ou_staff(request.user),
    }
    if ressources is not None and contexte["afficher_statistiques"]:
        contexte["statistiques"] = statistiques_pour_ressources(ressources)
    return contexte


def module_depuis_parametre(module_id) -> Module:
    if module_id in (None, ""):
        raise ValidationError({"module": "Le paramètre « module » est obligatoire."})
    try:
        return Module.objects.get(pk=module_id)
    except (Module.DoesNotExist, TypeError, ValueError):
        raise ValidationError({"module": "Module inconnu."})


class ResourceListView(APIView):
    """Liste les ressources d'un module que l'utilisateur a le droit de consulter."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        module = module_depuis_parametre(request.query_params.get("module"))
        verifier_consultation_module(request.user, module)  # 403 si A1 non inscrit

        ressources = (
            Resource.objects.filter(module=module)
            .select_related("module", "categorie", "uploaded_by")
            .prefetch_related("versions__uploaded_by")
        )
        categorie = request.query_params.get("categorie")
        if categorie:
            ressources = ressources.filter(categorie__code__iexact=categorie.strip())
        ressources = list(ressources)

        return Response(
            ResourceSerializer(
                ressources, many=True, context=contexte_ressource(request, ressources)
            ).data
        )


class ResourceUploadView(APIView):
    """Premier dépôt d'une ressource : droits vérifiés avant le fichier."""

    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        module = module_depuis_parametre(request.data.get("module"))
        verifier_depot_module(request.user, module)  # 403 pour un étudiant (A1)

        serializer = ResourceUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data

        resource = Resource.objects.create(
            titre=donnees["titre"],
            description=donnees.get("description", ""),
            module=module,
            categorie=donnees["categorie"],
            uploaded_by=request.user,
        )
        creer_version(resource, donnees["fichier"], request.user)

        return Response(
            ResourceSerializer(
                resource, context=contexte_ressource(request, [resource])
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ResourceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        resource = get_object_or_404(
            Resource.objects.select_related("module", "categorie", "uploaded_by"), pk=pk
        )
        verifier_consultation_module(request.user, resource.module)
        return Response(
            ResourceSerializer(
                resource, context=contexte_ressource(request, [resource])
            ).data
        )
