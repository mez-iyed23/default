"""Dépôt et consultation des ressources (R-01, R-03)."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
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
    verifier_epinglage,
    verifier_publication,
    verifier_suppression_ressource,
)
from academic_structure.models import Module
from versioning.services import creer_version
from versioning.stats import statistiques_pour_ressources

from .models import Resource
from .serializers import (
    ResourceEpinglageSerializer,
    ResourceSerializer,
    ResourceUploadSerializer,
)


def contexte_ressource(request, ressources=None) -> dict:
    """Contexte de sérialisation : rôle calculé une fois, statistiques groupées (R-05)."""
    contexte = {
        "request": request,
        "afficher_statistiques": est_enseignant_ou_staff(request.user),
    }
    if ressources is not None and contexte["afficher_statistiques"]:
        contexte["statistiques"] = statistiques_pour_ressources(ressources)
    return contexte


def filtre_epingle(valeur) -> bool:
    """Interprète le filtre « epingle » (true/false) de la liste."""
    normalisee = str(valeur).strip().lower()
    if normalisee in {"true", "1", "oui"}:
        return True
    if normalisee in {"false", "0", "non"}:
        return False
    raise ValidationError({"epingle": "Valeur attendue : true ou false."})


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
        epingle = request.query_params.get("epingle")
        if epingle is not None and epingle.strip() != "":
            ressources = ressources.filter(est_epingle=filtre_epingle(epingle))
        if not est_enseignant_ou_staff(request.user):
            # Publication planifiée : les A1 ne voient pas les ressources à venir.
            ressources = ressources.filter(
                Q(disponible_a_partir_de__isnull=True)
                | Q(disponible_a_partir_de__lte=timezone.now())
            )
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
            est_epingle=donnees.get("est_epingle", False),
            disponible_a_partir_de=donnees.get("disponible_a_partir_de"),
        )
        creer_version(
            resource,
            donnees["fichier"],
            request.user,
            note_version=donnees.get("note_version", ""),
        )

        return Response(
            ResourceSerializer(
                resource, context=contexte_ressource(request, [resource])
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ResourceEpinglageView(APIView):
    """Épingle ou désépingle une ressource : réservé aux enseignants (A2) et au staff."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        verifier_epinglage(request.user)  # 403 pour un étudiant (A1) ou un anonyme
        resource = get_object_or_404(
            Resource.objects.select_related("module", "categorie", "uploaded_by").prefetch_related(
                "versions__uploaded_by"
            ),
            pk=pk,
        )

        serializer = ResourceEpinglageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        donnees = serializer.validated_data
        # Valeur explicite si fournie, sinon bascule de l'état courant.
        epingle = donnees.get("est_epingle", not resource.est_epingle)

        if epingle != resource.est_epingle:
            resource.est_epingle = epingle
            resource.save(update_fields=["est_epingle", "updated_at"])

        return Response(
            ResourceSerializer(
                resource, context=contexte_ressource(request, [resource])
            ).data,
            status=status.HTTP_200_OK,
        )


class ResourceDetailView(APIView):
    """Détail, suppression : suppression réservée au déposant (A2) et au staff."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        resource = get_object_or_404(
            Resource.objects.select_related("module", "categorie", "uploaded_by"), pk=pk
        )
        verifier_consultation_module(request.user, resource.module)
        verifier_publication(request.user, resource)  # 403 si publication planifiée
        return Response(
            ResourceSerializer(
                resource, context=contexte_ressource(request, [resource])
            ).data
        )

    def delete(self, request, pk):
        resource = get_object_or_404(Resource, pk=pk)
        verifier_suppression_ressource(request.user, resource)  # 403 sinon
        # Les lignes suivent en CASCADE, mais pas les fichiers physiques :
        # on mémorise les chemins avant la suppression puis on nettoie le stockage.
        fichiers = []
        for version in resource.versions.all():
            if version.fichier:
                fichiers.append((version.fichier.storage, version.fichier.name))
        resource.delete()
        for stockage, chemin in fichiers:
            if stockage.exists(chemin):
                stockage.delete(chemin)
        return Response(status=status.HTTP_204_NO_CONTENT)
