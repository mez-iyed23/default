"""Forum de questions/réponses par module (R-06), protégé par les règles R-03."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from access_control.permissions import (
    est_enseignant_ou_staff,
    verifier_consultation_module,
    verifier_publication,
)
from organization.models import Module
from uploads.models import Resource

from .models import ForumMessage, ForumThread
from .serializers import (
    ForumMessageCreateSerializer,
    ForumMessageSerializer,
    ForumResoluSerializer,
    ForumThreadCreateSerializer,
    ForumThreadSerializer,
)

MESSAGE_RESOLU_REFUSE = (
    "Accès refusé : seul l'auteur du fil ou un enseignant (A2) peut le marquer comme résolu."
)


AUTEURS_PRECHARGES = ("auteur__role_assignments", "reponses__auteur__role_assignments")


def fils_prefetches():
    """Fils avec auteurs et rôles préchargés : un nombre constant de requêtes."""
    return ForumThread.objects.select_related("module", "auteur").prefetch_related(
        *AUTEURS_PRECHARGES
    )


def fil_autorise(request, thread_id, queryset=None) -> ForumThread:
    """Récupère le fil puis applique le contrôle d'accès du module (403 si non inscrit)."""
    fil = get_object_or_404(
        queryset if queryset is not None else fils_prefetches(), pk=thread_id
    )
    verifier_consultation_module(request.user, fil.module)
    return fil


class ForumThreadListCreateView(APIView):
    """GET : fils du module (plus récent d'abord). POST : nouvelle question."""

    permission_classes = [IsAuthenticated]

    def get(self, request, module_id):
        module = get_object_or_404(Module, pk=module_id)
        verifier_consultation_module(request.user, module)  # 403 si A1 non inscrit

        fils = (
            fils_prefetches()
            .filter(module=module)
            .order_by("-created_at")
        )
        return Response(ForumThreadSerializer(fils, many=True).data)

    def post(self, request, module_id):
        module = get_object_or_404(Module, pk=module_id)
        verifier_consultation_module(request.user, module)

        serializer = ForumThreadCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fil = ForumThread.objects.create(
            module=module,
            auteur=request.user,
            titre=serializer.validated_data["titre"],
            contenu=serializer.validated_data["contenu"],
        )
        return Response(ForumThreadSerializer(fil).data, status=status.HTTP_201_CREATED)


class ForumThreadReponsesView(APIView):
    """GET : le fil et toutes ses réponses. POST : poster une réponse."""

    permission_classes = [IsAuthenticated]

    def get(self, request, thread_id):
        fil = fil_autorise(request, thread_id, fils_prefetches())
        return Response(ForumThreadSerializer(fil).data)

    def post(self, request, thread_id):
        fil = fil_autorise(request, thread_id)

        serializer = ForumMessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = ForumMessage.objects.create(
            thread=fil,
            auteur=request.user,
            contenu=serializer.validated_data["contenu"],
        )
        return Response(
            ForumMessageSerializer(message).data, status=status.HTTP_201_CREATED
        )


class ResourceQuestionsView(APIView):
    """Q&R rattachées à une ressource : `GET|POST /resources/<pk>/questions/`.

    Les questions vivent dans le forum du module de la ressource (R-06) : le
    même fil est donc visible depuis la page module et depuis la ressource.
    """

    permission_classes = [IsAuthenticated]

    def _ressource(self, request, pk):
        resource = get_object_or_404(Resource.objects.select_related("module"), pk=pk)
        verifier_consultation_module(request.user, resource.module)
        verifier_publication(request.user, resource)
        return resource

    def get(self, request, pk):
        resource = self._ressource(request, pk)
        fils = fils_prefetches().filter(module=resource.module).order_by("-created_at")
        return Response(ForumThreadSerializer(fils, many=True).data)

    def post(self, request, pk):
        resource = self._ressource(request, pk)

        serializer = ForumThreadCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fil = ForumThread.objects.create(
            module=resource.module,
            auteur=request.user,
            titre=serializer.validated_data["titre"],
            contenu=serializer.validated_data["contenu"],
        )
        return Response(ForumThreadSerializer(fil).data, status=status.HTTP_201_CREATED)


class ResourceQuestionRepondreView(APIView):
    """Réponse à une question : `POST /resources/questions/<id>/repondre/`."""

    permission_classes = [IsAuthenticated]

    def post(self, request, question_id):
        fil = fil_autorise(request, question_id)

        serializer = ForumMessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = ForumMessage.objects.create(
            thread=fil,
            auteur=request.user,
            contenu=serializer.validated_data["contenu"],
        )
        return Response(
            ForumMessageSerializer(message).data, status=status.HTTP_201_CREATED
        )


class ForumThreadResoluView(APIView):
    """PATCH : marquer (ou démarquer) un fil comme résolu, auteur ou enseignant (A2)."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, thread_id):
        fil = fil_autorise(request, thread_id, fils_prefetches())

        if request.user.pk != fil.auteur_id and not est_enseignant_ou_staff(request.user):
            raise PermissionDenied(MESSAGE_RESOLU_REFUSE)

        serializer = ForumResoluSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        fil.est_resolu = serializer.validated_data["est_resolu"]
        fil.save(update_fields=["est_resolu"])
        return Response(ForumThreadSerializer(fil).data)
