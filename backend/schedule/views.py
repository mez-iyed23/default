"""API M1 - emploi du temps (montee sous ``/api/v1/schedule/``).

Les vues valident les entrees et deleguent toute regle metier aux services.
Les ecritures metier sont dans ``transaction.atomic`` : une erreur metier
(400/403/409) n'enregistre jamais d'ecriture partielle.
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import timedelta

from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.response import Response
from rest_framework.views import APIView

from academic_structure.models import Semester
from authorization.permissions import IsActiveAuthenticated
from authorization.services import has_any_role
from rest_framework.exceptions import ValidationError

from core.exceptions import PermissionDeniedError

from . import events
from .conflict_detection.services import find_conflicts
from .constants import ADMIN_ROLES, ROOM_WRITE_ROLES, TEACHER, PublicationStatus, SessionStatus
from .makeup_sessions.services import create_makeup, decide_makeup
from .models import Room, ScheduleSession, TimetablePublication
from .permissions import (
    admin_program_ids,
    can_read_schedule,
    has_role,
    is_superuser,
    visible_sessions,
)
from .publication.services import (
    approve_publication,
    cancel_publication,
    reject_publication,
    request_publication,
)
from .room_availability.services import availability, update_room
from .serializers import (
    AvailabilityQuerySerializer,
    ConflictCheckSerializer,
    DecisionSerializer,
    MakeupSerializer,
    PublicationRequestSerializer,
    PublicationSerializer,
    ReasonSerializer,
    RoomSerializer,
    ScheduleSessionSerializer,
    SessionCreateSerializer,
    SessionUpdateSerializer,
)
from .sessions.services import (
    cancel_session,
    create_sessions,
    delete_session,
    module_context,
    update_session,
)
from .timetable.ics import build_calendar
from .timetable.services import base_queryset, filtered, parse_date, parse_int, week_bounds


def ensure_reader(user) -> None:
    if not can_read_schedule(user):
        raise PermissionDeniedError("Votre role ne donne pas acces a l'emploi du temps.")


def ensure_admin(user) -> None:
    if not (is_superuser(user) or has_role(user, ADMIN_ROLES)):
        raise PermissionDeniedError("Action reservee aux responsables pedagogiques (N1, N2, N3).")


def visible_session(request, pk) -> ScheduleSession:
    """Seance visible par l'utilisateur, sinon 404 (pas de fuite par identifiant)."""
    return get_object_or_404(visible_sessions(base_queryset(), request.user), pk=pk)


def _serialize(sessions, request=None) -> list:
    context = {"request": request} if request is not None else {}
    return ScheduleSessionSerializer(sessions, many=True, context=context).data


def _one(session, request) -> dict:
    return ScheduleSessionSerializer(session, context={"request": request}).data


# --------------------------------------------------------------------------- salles
def _ensure_room_writer(user, faculty) -> None:
    if is_superuser(user):
        return
    if faculty is None:
        allowed = has_any_role(user, ("N3",))
    else:
        allowed = has_any_role(user, ROOM_WRITE_ROLES, faculty=faculty)
    if not allowed:
        raise PermissionDeniedError("La gestion des salles est reservee a N2 (faculte) et N3.")


class RoomListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsActiveAuthenticated]
    serializer_class = RoomSerializer
    search_fields = ["code", "name", "building"]
    ordering_fields = ["code", "capacity"]

    def get_queryset(self):
        ensure_reader(self.request.user)
        queryset = Room.objects.select_related("faculty").order_by("code")
        if self.request.query_params.get("active") in ("1", "true"):
            queryset = queryset.filter(is_active=True)
        kind = self.request.query_params.get("kind")
        if kind:
            queryset = queryset.filter(kind=kind)
        return queryset

    def perform_create(self, serializer):
        _ensure_room_writer(self.request.user, serializer.validated_data.get("faculty"))
        room = serializer.save()
        events.audit("room_created", actor=self.request.user, target=room,
                     after=RoomSerializer(room).data, request=self.request)


class RoomDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsActiveAuthenticated]
    serializer_class = RoomSerializer
    queryset = Room.objects.select_related("faculty")

    def get_object(self):
        ensure_reader(self.request.user)
        return super().get_object()

    def perform_update(self, serializer):
        room = serializer.instance
        _ensure_room_writer(self.request.user, room.faculty)
        if "faculty" in serializer.validated_data:
            _ensure_room_writer(self.request.user, serializer.validated_data["faculty"])
        before = RoomSerializer(room).data
        # Desactivation / maintenance : verifiees sous verrou de la salle (409).
        room = update_room(actor=self.request.user, room=room, data=serializer.validated_data, request=self.request)
        serializer.instance = room
        events.audit("room_updated", actor=self.request.user, target=room, before=before,
                     after=RoomSerializer(room).data, request=self.request)


class RoomAvailabilityView(APIView):
    """R13 - disponibilite d'une salle (ou de toutes) sur un creneau."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *ADMIN_ROLES))):
            raise PermissionDeniedError("Action reservee aux enseignants et responsables.")
        query = AvailabilityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        exclude = [data["exclude_session"]] if data.get("exclude_session") else []
        return Response(
            availability(
                day=data["date"],
                start=data["start_time"],
                end=data["end_time"],
                room=data.get("room"),
                min_capacity=data.get("min_capacity"),
                kind=data.get("kind"),
                exclude_ids=exclude,
            )
        )


# --------------------------------------------------------------------------- seances
class SessionListCreateView(generics.ListAPIView):
    permission_classes = [IsActiveAuthenticated]
    serializer_class = ScheduleSessionSerializer
    filter_backends = []  # filtres explicites et valides dans ``filtered``

    def get_queryset(self):
        ensure_reader(self.request.user)
        return filtered(self.request.query_params, self.request.user)

    def post(self, request):
        ensure_admin(request.user)
        serializer = SessionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        created = create_sessions(actor=request.user, data=serializer.validated_data, request=request)
        return Response(
            {"count": len(created), "results": _serialize(created, request)}, status=status.HTTP_201_CREATED
        )


class SessionDetailView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        ensure_reader(request.user)
        return Response(_one(visible_session(request, pk), request))

    def patch(self, request, pk):
        ensure_admin(request.user)
        session = visible_session(request, pk)
        serializer = SessionUpdateSerializer(data=request.data, instance=session, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        reason = data.pop("change_reason", "")
        session = update_session(actor=request.user, session=session, data=data, reason=reason, request=request)
        return Response(_one(visible_session(request, session.pk), request))

    def delete(self, request, pk):
        ensure_admin(request.user)
        delete_session(actor=request.user, session=visible_session(request, pk), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SessionCancelView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_admin(request.user)
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        session = cancel_session(
            actor=request.user, session=visible_session(request, pk),
            reason=body.validated_data["reason"], request=request,
        )
        return Response(_one(session, request))


class ConflictCheckView(APIView):
    """Verifie un creneau sans rien enregistrer (aide a la saisie)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        ensure_admin(request.user)
        serializer = ConflictCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        context = module_context(data["module"])
        conflicts = find_conflicts(
            day=data["date"],
            start=data["start_time"],
            end=data["end_time"],
            teacher_id=data["teacher"].pk,
            room_id=data["room"].pk,
            program_id=context["program"].pk,
            level=context["level"],
            academic_year_id=context["academic_year"].pk,
            group_label=data.get("group_label", ""),
            exclude_ids=[data["exclude_session"]] if data.get("exclude_session") else [],
        )
        return Response({"has_conflicts": bool(conflicts), "conflicts": conflicts})


class MakeupCreateView(APIView):
    """Bonus - rattrapage d'une seance annulee (demande A2 ou programmation N1/N2/N3)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *ADMIN_ROLES))):
            raise PermissionDeniedError("Action reservee aux enseignants et responsables.")
        serializer = MakeupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        makeup = create_makeup(
            actor=user, original=visible_session(request, pk), data=serializer.validated_data, request=request
        )
        return Response(_one(makeup, request), status=status.HTTP_201_CREATED)


class MakeupDecisionView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_admin(request.user)
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        makeup = decide_makeup(
            actor=request.user,
            makeup=visible_session(request, pk),
            approve=serializer.validated_data["action"] == "APPROVE",
            reason=serializer.validated_data["reason"],
            request=request,
        )
        return Response(_one(makeup, request))


# --------------------------------------------------------------------------- vues d'emploi du temps
class WeekTimetableView(APIView):
    """Semaine (lundi-dimanche) contenant ``date`` ; filtres identiques a la liste."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_reader(request.user)
        params = request.query_params.copy()
        day = parse_date(params, "date") or timezone.localdate()
        monday, sunday = week_bounds(day)
        params["date_from"], params["date_to"] = monday.isoformat(), sunday.isoformat()
        sessions = list(filtered(params, request.user))
        days = OrderedDict()
        for offset in range(7):
            current = monday + timedelta(days=offset)
            days[current] = []
        data = _serialize(sessions, request)
        for session, item in zip(sessions, data):
            days[session.date].append(item)
        return Response(
            {
                "week_start": monday.isoformat(),
                "week_end": sunday.isoformat(),
                "count": len(sessions),
                "days": [
                    {"date": current.isoformat(), "weekday": current.isoweekday(), "sessions": items}
                    for current, items in days.items()
                ],
            }
        )


ICS_MAX_EVENTS = 2000


class _AnyAcceptNegotiation(BaseContentNegotiation):
    """Le fichier .ics est servi quel que soit ``Accept`` (agendas, navigateurs) ;
    les erreurs restent rendues en JSON (format P1)."""

    def select_parser(self, request, parsers):
        return parsers[0] if parsers else None

    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type


class TimetableIcsView(APIView):
    """Export iCalendar (.ics) des seances visibles et diffusees (memes filtres).

    Sans ``date_from`` ni ``semester``, l'export part de la semaine precedente.
    Les brouillons, rattrapages demandes ou refuses ne sont jamais exportes.
    """

    permission_classes = [IsActiveAuthenticated]
    content_negotiation_class = _AnyAcceptNegotiation

    def get(self, request):
        ensure_reader(request.user)
        params = request.query_params.copy()
        if not params.get("date_from") and not params.get("semester"):
            params["date_from"] = (timezone.localdate() - timedelta(days=7)).isoformat()
        sessions = (
            filtered(params, request.user)
            .filter(
                Q(status=SessionStatus.PUBLISHED)
                | Q(status=SessionStatus.CANCELLED, published_at__isnull=False)
            )[:ICS_MAX_EVENTS]
        )
        response = HttpResponse(build_calendar(sessions), content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="emploi-du-temps.ics"'
        response["Cache-Control"] = "no-store"
        return response


class SemesterTimetableView(APIView):
    """Toutes les seances visibles d'un semestre, regroupees par semaine."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_reader(request.user)
        semester_id = parse_int(request.query_params, "semester")
        if semester_id is None:
            raise ValidationError({"semester": ["Ce parametre est obligatoire."]})
        semester = get_object_or_404(Semester.objects.select_related("program", "academic_year"), pk=semester_id)
        sessions = list(filtered(request.query_params, request.user))
        data = _serialize(sessions, request)
        weeks: OrderedDict = OrderedDict()
        for session, item in zip(sessions, data):
            monday, _ = week_bounds(session.date)
            weeks.setdefault(monday, []).append(item)
        return Response(
            {
                "semester": {
                    "id": semester.pk,
                    "label": str(semester),
                    "program": semester.program_id,
                    "program_code": semester.program.code,
                    "academic_year": semester.academic_year_id,
                    "start_date": semester.start_date or semester.academic_year.start_date,
                    "end_date": semester.end_date or semester.academic_year.end_date,
                    "published": TimetablePublication.objects.filter(
                        semester=semester, status=PublicationStatus.PUBLISHED
                    ).exists(),
                },
                "count": len(sessions),
                "weeks": [{"week_start": monday.isoformat(), "sessions": items} for monday, items in weeks.items()],
            }
        )


class SemesterOverviewView(APIView):
    """Vue administrative : etat de chaque semestre de la portee (brouillons, publiees...)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_admin(request.user)
        scope = admin_program_ids(request.user)
        semesters = Semester.objects.select_related("program", "academic_year")
        if scope is not None:
            semesters = semesters.filter(program_id__in=scope)
        year = parse_int(request.query_params, "academic_year")
        if year is not None:
            semesters = semesters.filter(academic_year_id=year)
        program = parse_int(request.query_params, "program")
        if program is not None:
            semesters = semesters.filter(program_id=program)
        counts = {
            row["semester"]: row
            for row in ScheduleSession.objects.filter(semester__in=semesters)
            .values("semester")
            .annotate(
                drafts=Count("pk", filter=Q(status="DRAFT")),
                published=Count("pk", filter=Q(status="PUBLISHED")),
                cancelled=Count("pk", filter=Q(status="CANCELLED")),
                requested=Count("pk", filter=Q(status="REQUESTED")),
            )
        }
        pending = set(
            TimetablePublication.objects.filter(semester__in=semesters, status=PublicationStatus.PENDING)
            .values_list("semester_id", flat=True)
        )
        results = []
        for semester in semesters.order_by("program__code", "-academic_year__start_date", "number"):
            row = counts.get(semester.pk, {})
            results.append(
                {
                    "id": semester.pk,
                    "label": str(semester),
                    "number": semester.number,
                    "program": semester.program_id,
                    "program_code": semester.program.code,
                    "academic_year": semester.academic_year_id,
                    "academic_year_label": semester.academic_year.label,
                    "drafts": row.get("drafts", 0),
                    "published": row.get("published", 0),
                    "cancelled": row.get("cancelled", 0),
                    "makeup_requests": row.get("requested", 0),
                    "pending_publication": semester.pk in pending,
                }
            )
        return Response({"count": len(results), "results": results})


# --------------------------------------------------------------------------- publication
class PublicationListCreateView(generics.ListAPIView):
    permission_classes = [IsActiveAuthenticated]
    serializer_class = PublicationSerializer
    filter_backends = []

    def get_queryset(self):
        ensure_admin(self.request.user)
        queryset = TimetablePublication.objects.select_related(
            "semester__program", "semester__academic_year", "program", "requested_by", "decided_by"
        ).order_by("-created_at")
        scope = admin_program_ids(self.request.user)
        if scope is not None:
            queryset = queryset.filter(program_id__in=scope)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        semester = parse_int(self.request.query_params, "semester")
        if semester is not None:
            queryset = queryset.filter(semester_id=semester)
        return queryset

    def post(self, request):
        ensure_admin(request.user)
        body = PublicationRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        semester = get_object_or_404(Semester.objects.select_related("program__department__faculty"),
                                     pk=body.validated_data["semester"])
        publication = request_publication(
            actor=request.user, semester=semester, comment=body.validated_data["comment"], request=request
        )
        return Response(PublicationSerializer(publication).data, status=status.HTTP_201_CREATED)


class _PublicationActionView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def publication(self, request, pk) -> TimetablePublication:
        ensure_admin(request.user)
        queryset = TimetablePublication.objects.select_related("program__department__faculty", "workflow")
        scope = admin_program_ids(request.user)
        if scope is not None:
            queryset = queryset.filter(program_id__in=scope)
        return get_object_or_404(queryset, pk=pk)


class PublicationApproveView(_PublicationActionView):
    def post(self, request, pk):
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        publication = approve_publication(
            actor=request.user, publication=self.publication(request, pk),
            reason=body.validated_data["reason"], request=request,
        )
        return Response(PublicationSerializer(publication).data)


class PublicationRejectView(_PublicationActionView):
    def post(self, request, pk):
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        publication = reject_publication(
            actor=request.user, publication=self.publication(request, pk),
            reason=body.validated_data["reason"], request=request,
        )
        return Response(PublicationSerializer(publication).data)


class PublicationCancelView(_PublicationActionView):
    def post(self, request, pk):
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        publication = cancel_publication(
            actor=request.user, publication=self.publication(request, pk),
            reason=body.validated_data["reason"], request=request,
        )
        return Response(PublicationSerializer(publication).data)

