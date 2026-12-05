"""API M0 sous ``/api/v1/charges/`` (campagnes de voeux et affectation des charges)."""
from __future__ import annotations

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from academic_structure.models import Department, Program
from authorization.permissions import IsActiveAuthenticated
from authorization.services import active_grants, has_any_role
from core.exceptions import PermissionDeniedError

from schedule.constants import ADMIN_ROLES, TEACHER

from . import services
from .models import CampaignStatus, ChargeProposal, ProposalStatus, TeacherWish, WishCampaign, WishStatus
from .serializers import (
    CampaignSerializer,
    CampaignWriteSerializer,
    ConfirmSerializer,
    DirectAssignmentSerializer,
    NeedSerializer,
    NeedWriteSerializer,
    ProposalAdjustSerializer,
    ProposalSerializer,
    WishSheetSerializer,
    WishWriteSerializer,
)


def _is_admin(user) -> bool:
    return bool(getattr(user, "is_superuser", False)) or has_any_role(user, ADMIN_ROLES)


def visible_campaigns(user):
    """Campagnes du perimetre : departement, faculte, parcours ou global."""
    if getattr(user, "is_superuser", False):
        return WishCampaign.objects.all()
    department_ids: set[int] = set()
    global_scope = False
    # Seules les attributions d'enseignant (A2) et de pilotage ouvrent la
    # visibilite : une attribution globale A1/A3 ne donne pas acces aux
    # campagnes de tous les departements.
    for grant in active_grants(user).filter(role__code__in=(TEACHER, *ADMIN_ROLES)):
        if grant.program_id:
            department_ids.add(grant.program.department_id)
        elif grant.department_id:
            department_ids.add(grant.department_id)
        elif grant.faculty_id:
            department_ids.update(
                Department.objects.filter(faculty_id=grant.faculty_id).values_list("id", flat=True)
            )
        else:
            global_scope = True
    queryset = WishCampaign.objects.all() if global_scope else WishCampaign.objects.filter(department_id__in=department_ids)
    if not _is_admin(user) and not global_scope:
        # Un enseignant ne voit que les campagnes de ses departements (une
        # attribution globale couvre tous les departements).
        queryset = queryset.filter(department_id__in=department_ids)
    return queryset.select_related("department", "academic_year")


def _campaign(request, pk) -> WishCampaign:
    campaign = get_object_or_404(visible_campaigns(request.user), pk=pk)
    return services.refresh_campaign(campaign, request=request)


class CampaignListCreateView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        # ``visible_campaigns`` scope deja la liste au perimetre de
        # l'utilisateur (departement/faculte/parcours ou global) : filtrer en
        # plus sur ``wishes__teacher`` exclurait a tort toute campagne
        # ouverte a laquelle l'enseignant n'a pas encore repondu, l'empechant
        # de jamais soumettre sa toute premiere fiche de voeux (V-02).
        queryset = visible_campaigns(request.user)
        status_filter = request.query_params.get("status")
        if status_filter in CampaignStatus.values:
            queryset = queryset.filter(status=status_filter)
        campaigns = [services.refresh_campaign(item, request=request) for item in queryset.distinct()]
        return Response({"count": len(campaigns), "results": CampaignSerializer(campaigns, many=True).data})

    def post(self, request):
        if not _is_admin(request.user):
            raise PermissionDeniedError("Seul N1 (ou au-dessus) ouvre une campagne de voeux.")
        body = CampaignWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        campaign = services.open_campaign(actor=request.user, request=request, **body.validated_data)
        return Response(CampaignSerializer(campaign).data, status=status.HTTP_201_CREATED)


class CampaignDetailView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        return Response(CampaignSerializer(_campaign(request, pk)).data)


class CampaignCloseView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        campaign = services.close_campaign(actor=request.user, campaign=_campaign(request, pk), request=request)
        return Response(CampaignSerializer(campaign).data)


class CampaignRemindView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        campaign = _campaign(request, pk)
        services.ensure_campaign_admin(request.user, campaign)
        reminded = services.send_reminders()
        return Response({"reminded": len(reminded)})


class NeedListCreateView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        campaign = _campaign(request, pk)
        needs = campaign.needs.select_related("module").order_by("module__code", "session_type")
        return Response({"count": needs.count(), "results": NeedSerializer(needs, many=True).data})

    def post(self, request, pk):
        body = NeedWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        need = services.add_need(
            actor=request.user, campaign=_campaign(request, pk), request=request, **body.validated_data
        )
        return Response(NeedSerializer(need).data, status=status.HTTP_201_CREATED)


class CampaignWishView(APIView):
    """Fiche de voeux de l'enseignant connecte (lecture et depot)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        campaign = _campaign(request, pk)
        sheet = (
            TeacherWish.objects.filter(campaign=campaign, teacher=request.user)
            .prefetch_related("choices__module")
            .first()
        )
        if sheet is None:
            return Response({"campaign": campaign.pk, "status": None, "choices": [],
                             "preferred_slots": [], "unavailable_slots": []})
        return Response(WishSheetSerializer(sheet).data)

    def post(self, request, pk):
        body = WishWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        data["choices"] = [dict(item, module=item["module"]) for item in data["choices"]]
        sheet = services.save_wishes(
            actor=request.user, campaign=_campaign(request, pk), request=request, **data
        )
        sheet = TeacherWish.objects.prefetch_related("choices__module").get(pk=sheet.pk)
        return Response(WishSheetSerializer(sheet).data, status=status.HTTP_201_CREATED)


class WishListView(APIView):
    """N1 : fiches deposees (suivi des voeux)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        campaign = _campaign(request, pk)
        services.ensure_campaign_admin(request.user, campaign)
        if not request.user.is_superuser:
            pass
        sheets = (
            campaign.wishes.select_related("teacher")
            .prefetch_related("choices__module")
            .order_by("teacher__last_name", "teacher__first_name")
        )
        return Response(
            {
                "count": sheets.count(),
                "submitted": sheets.filter(status=WishStatus.SUBMITTED).count(),
                "results": WishSheetSerializer(sheets, many=True).data,
            }
        )


class CampaignGenerateView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        proposals = services.generate_proposals(actor=request.user, campaign=_campaign(request, pk), request=request)
        return Response(
            {"count": len(proposals), "results": ProposalSerializer(proposals, many=True).data},
            status=status.HTTP_201_CREATED,
        )


class ProposalListView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        campaign = _campaign(request, pk)
        services.ensure_campaign_admin(request.user, campaign)
        proposals = campaign.proposals.select_related("module", "teacher").order_by(
            "module__code", "session_type", "teacher__last_name"
        )
        return Response({"count": proposals.count(), "results": ProposalSerializer(proposals, many=True).data})


class ProposalDetailView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def patch(self, request, pk):
        proposal = get_object_or_404(ChargeProposal.objects.select_related("campaign__department", "module", "teacher"), pk=pk)
        services.ensure_campaign_admin(request.user, proposal.campaign)
        body = ProposalAdjustSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        proposal = services.adjust_proposal(actor=request.user, proposal=proposal, request=request, **body.validated_data)
        return Response(ProposalSerializer(proposal).data)


class CampaignConfirmView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        body = ConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        result = services.confirm_proposals(
            actor=request.user, campaign=_campaign(request, pk), ids=body.validated_data["ids"], request=request
        )
        rows = [
            {**ProposalSerializer(item["proposal"]).data, "validation": item["validation"]}
            for item in result["results"]
        ]
        return Response({"count": len(rows), "results": rows})


class CampaignDirectAssignView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        body = DirectAssignmentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        proposal = services.assign_direct(
            actor=request.user, campaign=_campaign(request, pk), request=request, **body.validated_data
        )
        data = ProposalSerializer(proposal).data
        data["validation"] = getattr(proposal, "validation", None)
        return Response(data, status=status.HTTP_201_CREATED)


class CandidateListView(APIView):
    """Enseignants du departement (voeux, affectation directe)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        campaign = _campaign(request, pk)
        services.ensure_campaign_admin(request.user, campaign)
        teachers = services.department_teachers(campaign.department).order_by("last_name", "first_name")
        return Response(
            {
                "count": teachers.count(),
                "results": [
                    {
                        "id": teacher.pk,
                        "matricule": teacher.matricule,
                        "name": teacher.nom_complet or teacher.matricule,
                        "is_vacataire": services.is_vacataire(teacher),
                    }
                    for teacher in teachers
                ],
            }
        )


class CampaignDashboardView(APIView):
    """TB-03 : voeux, couverture, sous-charge et surcharge."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        return Response(services.dashboard(campaign=_campaign(request, pk), actor=request.user))


class MyProposalsView(APIView):
    """Enseignant : ses charges (voeux et affectations)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        proposals = ChargeProposal.objects.filter(teacher=request.user).select_related(
            "module", "teacher", "campaign"
        ).order_by("-campaign__opens_at", "module__code")
        if not has_any_role(request.user, (TEACHER,)) and not _is_admin(request.user):
            raise PermissionDeniedError("Action reservee aux enseignants.")
        return Response({"count": proposals.count(), "results": ProposalSerializer(proposals, many=True).data})
