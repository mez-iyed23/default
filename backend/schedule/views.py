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

from academic_structure.models import AcademicYear, DebtEnrollment, Department, Semester
from authorization.permissions import IsActiveAuthenticated
from authorization.services import has_any_role
from rest_framework.exceptions import ValidationError

from core.exceptions import PermissionDeniedError

from . import events
from .calendar import services as calendar_services
from .debt_choices import services as debt_choice_services
from .department_settings import services as department_settings_services
from .calendar.services import slot_grid
from .teacher_absences import services as absence_services
from .reports import services as report_services
from .conflict_detection.services import conflict_report, find_conflicts, find_warnings, suggest_resolutions
from .constants import (
    ADMIN_ROLES,
    BLOCKING_STATUSES,
    COURSE_WRITE_ROLES,
    LUNCH_BREAK,
    ROOM_WRITE_ROLES,
    TEACHER,
    WEEK_DAY_COUNT,
    PublicationStatus,
    SessionStatus,
)
from .extra_sessions.services import create_extra, decide_extra
from .makeup_sessions.services import create_makeup, decide_makeup
from .exam_sessions import services as exam_services
from .models import ExamSession, Room, RoomBooking, ScheduleSession, TimetablePublication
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
    publish_timetable,
    reject_publication,
    request_publication,
)
from .room_availability.services import availability, update_room
from .room_bookings.services import create_booking
from .serializers import (
    AbsenceDecisionSerializer,
    AbsenceReasonSerializer,
    AvailabilityQuerySerializer,
    CalendarEntrySerializer,
    CalendarEntryWriteSerializer,
    ConflictCheckSerializer,
    DecisionSerializer,
    ExamConflictQuerySerializer,
    ExamCreateSerializer,
    ExamSessionSerializer,
    ExamUpdateSerializer,
    ExtraClassCreateSerializer,
    MakeupSerializer,
    PublicationRequestSerializer,
    PublicationSerializer,
    ReasonSerializer,
    RoomBookingCreateSerializer,
    RoomBookingSerializer,
    RoomSerializer,
    ScheduleSessionSerializer,
    SessionCreateSerializer,
    SessionUpdateSerializer,
    TeacherAbsenceSerializer,
)
from .sessions.services import (
    cancel_session,
    create_sessions,
    delete_session,
    expected_headcount,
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


def ensure_course_writer(user) -> None:
    """Creation / modification des cours : departement (N1) et supervision (N3).

    Le doyen (N2) est strictement en lecture seule sur les cours et l'emploi du
    temps ; son seul acte d'ecriture est la decision d'exclusion (M2).
    """
    if not (is_superuser(user) or has_role(user, COURSE_WRITE_ROLES)):
        raise PermissionDeniedError(
            "Seul le departement (N1) peut creer ou modifier les cours ; le doyen (N2) "
            "dispose d'un acces en lecture seule."
        )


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


class _AnyAcceptNegotiation(BaseContentNegotiation):
    """Le fichier .ics est servi quel que soit ``Accept`` (agendas, navigateurs) ;
    les erreurs restent rendues en JSON (format P1)."""

    def select_parser(self, request, parsers):
        return parsers[0] if parsers else None

    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type


class RoomListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsActiveAuthenticated]
    serializer_class = RoomSerializer
    search_fields = ["code", "name", "building"]
    ordering_fields = ["code", "capacity"]

    def get_queryset(self):
        ensure_reader(self.request.user)
        queryset = Room.objects.select_related("faculty", "department").order_by("code")
        if self.request.query_params.get("active") in ("1", "true"):
            queryset = queryset.filter(is_active=True)
        kind = self.request.query_params.get("kind")
        if kind:
            queryset = queryset.filter(kind=kind)
        department = parse_int(self.request.query_params, "department")
        if department:
            # RG-05 : salles affectees a ce departement + salles communes.
            queryset = queryset.filter(Q(department_id=department) | Q(department__isnull=True))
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


class RoomBookingListCreateView(APIView):
    """Reservation directe de salle par un enseignant (confirmation immediate).

    * ``POST`` : A2 uniquement ; valide les conflits puis confirme et notifie
      le departement (aucune validation N1) ;
    * ``GET`` : enseignant (ses reservations), N1/N2/N3 (lecture).
    """

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        if not (
            is_superuser(user)
            or has_role(user, (TEACHER, *ADMIN_ROLES))
        ):
            raise PermissionDeniedError("Acces reserve aux enseignants et responsables.")
        queryset = RoomBooking.objects.select_related("room", "teacher", "module").order_by(
            "date", "start_time"
        )
        if not (is_superuser(user) or has_role(user, ADMIN_ROLES)):
            queryset = queryset.filter(teacher=user)
        day = parse_date(request.query_params, "date")
        if day:
            queryset = queryset.filter(date=day)
        room = parse_int(request.query_params, "room")
        if room:
            queryset = queryset.filter(room_id=room)
        status_filter = (request.query_params.get("status") or "").strip().upper()
        if status_filter in (RoomBooking.Status.CONFIRMED, RoomBooking.Status.CANCELLED):
            queryset = queryset.filter(status=status_filter)
        rows = list(queryset[:200])
        return Response(
            {"count": len(rows), "results": RoomBookingSerializer(rows, many=True).data}
        )

    def post(self, request):
        serializer = RoomBookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = create_booking(
            actor=request.user, data=serializer.validated_data, request=request
        )
        return Response(
            RoomBookingSerializer(booking).data, status=status.HTTP_201_CREATED
        )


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
        ensure_course_writer(request.user)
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
        ensure_course_writer(request.user)
        session = visible_session(request, pk)
        serializer = SessionUpdateSerializer(data=request.data, instance=session, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        reason = data.pop("change_reason", "")
        session = update_session(actor=request.user, session=session, data=data, reason=reason, request=request)
        return Response(_one(visible_session(request, session.pk), request))

    def delete(self, request, pk):
        ensure_course_writer(request.user)
        delete_session(actor=request.user, session=visible_session(request, pk), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SessionCancelView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_course_writer(request.user)
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        session = cancel_session(
            actor=request.user, session=visible_session(request, pk),
            reason=body.validated_data["reason"], request=request,
        )
        return Response(_one(session, request))


class ConflictCheckView(APIView):
    """Verifie un creneau sans rien enregistrer (aide a la saisie).

    Renvoie les conflits bloquants, les avertissements non bloquants (RG-08) et
    des solutions de resolution re-verifiees (CDC M1 : au moins 3 si possible).
    """

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        ensure_admin(request.user)
        serializer = ConflictCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        context = module_context(data["module"])
        exclude = [data["exclude_session"]] if data.get("exclude_session") else []
        resource = {
            "day": data["date"],
            "start": data["start_time"],
            "end": data["end_time"],
            "teacher_id": data["teacher"].pk,
            "room_id": data["room"].pk,
            "program_id": context["program"].pk,
            "level": context["level"],
            "academic_year_id": context["academic_year"].pk,
            "group_label": data.get("group_label", ""),
            "exclude_ids": exclude,
        }
        conflicts = find_conflicts(**resource)
        warnings = find_warnings(
            session_type=data.get("session_type", ""),
            module_id=data["module"].pk,
            **{key: value for key, value in resource.items() if key != "room_id"},
        )
        suggestions = []
        if conflicts:
            suggestions = suggest_resolutions(
                **resource,
                session_type=data.get("session_type", ""),
                program=context["program"],
                headcount=expected_headcount(
                    context["program"], context["level"], context["academic_year"], data.get("group_label", "")
                ),
            )
        return Response(
            {
                "has_conflicts": bool(conflicts),
                "conflicts": conflicts,
                "warnings": warnings,
                "suggestions": suggestions,
            }
        )


class ExamListCreateView(generics.ListAPIView):
    """CDC M1 : planning des examens (EMD) du perimetre."""

    permission_classes = [IsActiveAuthenticated]
    serializer_class = ExamSessionSerializer
    filter_backends = []

    def get_queryset(self):
        ensure_reader(self.request.user)
        queryset = exam_services.visible_exams(
            ExamSession.objects.select_related("module", "program", "room", "academic_year"),
            self.request.user,
        )
        params = self.request.query_params
        program = parse_int(params, "program")
        if program:
            queryset = queryset.filter(program_id=program)
        level = parse_int(params, "level")
        if level:
            queryset = queryset.filter(level=level)
        status_value = (params.get("status") or "").strip().upper()
        if status_value in (SessionStatus.DRAFT, SessionStatus.PUBLISHED):
            queryset = queryset.filter(status=status_value)
        date_from = parse_date(params, "date_from")
        if date_from:
            queryset = queryset.filter(date__gte=date_from)
        date_to = parse_date(params, "date_to")
        if date_to:
            queryset = queryset.filter(date__lte=date_to)
        return queryset.order_by("date", "start_time", "program__code")

    def post(self, request):
        ensure_course_writer(request.user)
        serializer = ExamCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        exam = exam_services.create_exam(
            actor=request.user, request=request, **serializer.validated_data
        )
        return Response(
            ExamSessionSerializer(exam, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


def _visible_exam(request, pk) -> ExamSession:
    queryset = exam_services.visible_exams(
        ExamSession.objects.select_related("module", "program", "room", "academic_year"), request.user
    )
    return get_object_or_404(queryset, pk=pk)


class ExamDetailView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk):
        ensure_reader(request.user)
        exam = _visible_exam(request, pk)
        return Response(ExamSessionSerializer(exam, context={"request": request}).data)

    def patch(self, request, pk):
        ensure_course_writer(request.user)
        exam = _visible_exam(request, pk)
        serializer = ExamUpdateSerializer(data=request.data, instance=exam, partial=True)
        serializer.is_valid(raise_exception=True)
        exam = exam_services.update_exam(
            actor=request.user, exam=exam, data=dict(serializer.validated_data), request=request
        )
        return Response(ExamSessionSerializer(exam, context={"request": request}).data)

    def delete(self, request, pk):
        ensure_course_writer(request.user)
        exam_services.delete_exam(actor=request.user, exam=_visible_exam(request, pk), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExamPublishView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_course_writer(request.user)
        exam = exam_services.publish_exam(actor=request.user, exam=_visible_exam(request, pk), request=request)
        return Response(ExamSessionSerializer(exam, context={"request": request}).data)


class ExamConflictCheckView(APIView):
    """CDC M1 : conflits bloquants d'un examen, sans enregistrement."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        ensure_admin(request.user)
        serializer = ExamConflictQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        context = module_context(data["module"])
        exam_services.ensure_exam_admin(request.user, context["program"])
        conflicts = exam_services.exam_conflicts(
            day=data["date"],
            start=data["start_time"],
            end=data["end_time"],
            room_id=data["room"].pk,
            program_id=context["program"].pk,
            level=context["level"],
            academic_year_id=context["academic_year"].pk,
            exclude_ids=[data["exclude_exam"]] if data.get("exclude_exam") else [],
        )
        return Response({"has_conflicts": bool(conflicts), "conflicts": conflicts})


class ExamPdfView(APIView):
    """M5 / D-02 : planning des EMD publies (PDF), par specialite si ``program`` fourni.

    Le client telecharge avec ``Accept: application/pdf`` : la negociation
    accepte tout ``Accept`` (comme les autres PDF), les erreurs restent en JSON.
    """

    permission_classes = [IsActiveAuthenticated]
    content_negotiation_class = _AnyAcceptNegotiation

    def get(self, request):
        title, payload = report_services.exam_pdf(
            user=request.user,
            date_from=parse_date(request.query_params, "date_from"),
            date_to=parse_date(request.query_params, "date_to"),
            program_id=parse_int(request.query_params, "program"),
            academic_year_id=parse_int(request.query_params, "academic_year"),
        )
        return _pdf_response(title, payload)


class ConflictReportView(APIView):
    """CDC M1 : rapport des conflits constates sur une periode (perimetre du role)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_admin(request.user)
        params = request.query_params
        date_from = parse_date(params, "date_from", required=True)
        date_to = parse_date(params, "date_to", required=True)
        if date_to < date_from:
            raise ValidationError({"date_to": ["La fin de periode precede son debut."]})
        if (date_to - date_from).days > 120:
            raise ValidationError({"date_to": ["Le rapport est limite a 120 jours."]})
        queryset = visible_sessions(base_queryset(), request.user).filter(
            status__in=BLOCKING_STATUSES, date__gte=date_from, date__lte=date_to
        )
        program = parse_int(params, "program")
        if program:
            queryset = queryset.filter(program_id=program)
        return Response(conflict_report(queryset, date_from=date_from, date_to=date_to))


class MakeupCreateView(APIView):
    """Bonus - rattrapage d'une seance annulee (demande A2 ou programmation N1/N2/N3)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *COURSE_WRITE_ROLES))):
            raise PermissionDeniedError("Action reservee aux enseignants et responsables.")
        serializer = MakeupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        makeup = create_makeup(
            actor=user, original=visible_session(request, pk), data=serializer.validated_data, request=request
        )
        return Response(_one(makeup, request), status=status.HTTP_201_CREATED)


class ExtraClassListCreateView(APIView):
    """Cours supplementaires : demande A2 (ou programmation N1/N2/N3) et liste."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *ADMIN_ROLES))):
            raise PermissionDeniedError("Action reservee aux enseignants et responsables.")
        queryset = visible_sessions(base_queryset(), user).filter(is_extra=True)
        if not (is_superuser(user) or has_role(user, ADMIN_ROLES)):
            queryset = queryset.filter(teacher=user)
        status_param = (request.query_params.get("status") or "").strip().upper()
        if status_param:
            queryset = queryset.filter(status=status_param)
        rows = list(queryset.select_related("module", "program", "teacher", "room")[:200])
        return Response({"count": len(rows), "results": _serialize(rows, request)})

    def post(self, request):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *COURSE_WRITE_ROLES))):
            raise PermissionDeniedError(
                "Seul un enseignant ou le departement peut demander un cours supplementaire."
            )
        serializer = ExtraClassCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        extra = create_extra(actor=user, data=serializer.validated_data, request=request)
        return Response(_one(extra, request), status=status.HTTP_201_CREATED)


class ExtraClassDecisionView(APIView):
    """N1/N2/N3 accepte (publication + notification) ou refuse un cours supplementaire."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_course_writer(request.user)
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        extra = decide_extra(
            actor=request.user,
            extra=visible_session(request, pk),
            approve=serializer.validated_data["action"] == "APPROVE",
            reason=serializer.validated_data["reason"],
            request=request,
        )
        return Response(_one(extra, request))


class QrDeadlineListView(APIView):
    """M2/M3 : compteur de 20 minutes des seances du jour de l'enseignant."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER,))):
            raise PermissionDeniedError("Ce compteur est reserve aux enseignants.")
        day = parse_date(request.query_params, "date") or timezone.localdate()
        sessions = (
            ScheduleSession.objects.filter(teacher=user, date=day, status=SessionStatus.PUBLISHED)
            .select_related("module", "program", "teacher", "room", "semester", "academic_year")
            .order_by("start_time")
        )
        results = []
        for session in sessions:
            results.append(
                {
                    **absence_services.qr_no_show_state(session),
                    "session": _one(session, request),
                }
            )
        return Response({"date": day.isoformat(), "count": len(results), "results": results})


class SessionNoShowView(APIView):
    """Etat du compteur QR d'une seance et application du no-show (20 min)."""

    permission_classes = [IsActiveAuthenticated]

    def _check(self, request, session):
        user = request.user
        if session.teacher_id == user.pk or is_superuser(user) or has_role(user, ADMIN_ROLES):
            return
        raise PermissionDeniedError("Acces refuse a cette seance.")

    def get(self, request, pk):
        session = visible_session(request, pk)
        self._check(request, session)
        return Response(absence_services.qr_no_show_state(session))

    def post(self, request, pk):
        session = visible_session(request, pk)
        self._check(request, session)
        return Response(
            absence_services.enforce_no_show(session=session, actor=request.user, request=request)
        )


class SessionNoShowResetView(APIView):
    """Bouton 'Reinitialiser le compteur' : leve l'absence en cours et repart
    sur une fenetre fraiche a partir de maintenant."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        session = visible_session(request, pk)
        if not (
            session.teacher_id == request.user.pk
            or is_superuser(request.user)
            or has_role(request.user, ADMIN_ROLES)
        ):
            raise PermissionDeniedError("Acces refuse a cette seance.")
        return Response(
            absence_services.reset_no_show(session=session, actor=request.user, request=request)
        )


class MakeupDecisionView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_course_writer(request.user)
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
    """Semaine universitaire (dimanche-jeudi, RG-01) contenant ``date``."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_reader(request.user)
        params = request.query_params.copy()
        day = parse_date(params, "date") or timezone.localdate()
        week_start, week_end = week_bounds(day)
        params["date_from"], params["date_to"] = week_start.isoformat(), week_end.isoformat()
        sessions = list(filtered(params, request.user))
        days = OrderedDict()
        for offset in range(WEEK_DAY_COUNT):
            current = week_start + timedelta(days=offset)
            days[current] = []
        data = _serialize(sessions, request)
        for session, item in zip(sessions, data):
            days[session.date].append(item)
        return Response(
            {
                "week_start": week_start.isoformat(),
                "week_end": week_end.isoformat(),
                "count": len(sessions),
                "days": [
                    {"date": current.isoformat(), "weekday": current.isoweekday(), "sessions": items}
                    for current, items in days.items()
                ],
            }
        )


ICS_MAX_EVENTS = 2000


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
        ensure_course_writer(request.user)
        body = PublicationRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        semester = get_object_or_404(Semester.objects.select_related("program__department__faculty"),
                                     pk=body.validated_data["semester"])
        publication = request_publication(
            actor=request.user, semester=semester, comment=body.validated_data["comment"], request=request
        )
        return Response(PublicationSerializer(publication).data, status=status.HTTP_201_CREATED)


class PublicationPublishView(APIView):
    """CDC §3 / §9 étape 4 : publication directe par N1 dans son département."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        body = PublicationRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        semester = get_object_or_404(
            Semester.objects.select_related("program__department__faculty"),
            pk=body.validated_data["semester"],
        )
        publication = publish_timetable(
            actor=request.user,
            semester=semester,
            comment=body.validated_data["comment"],
            request=request,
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
        ensure_course_writer(request.user)
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        publication = cancel_publication(
            actor=request.user, publication=self.publication(request, pk),
            reason=body.validated_data["reason"], request=request,
        )
        return Response(PublicationSerializer(publication).data)


# --------------------------------------------------------------------------- calendrier academique
class SlotGridView(APIView):
    """Grille horaire du CDC M1 (six creneaux, pause 12:50-13:00), ou celle du
    departement (RG-02) quand ``department`` est fourni et parametre."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_reader(request.user)
        day = parse_date(request.query_params, "date")
        year_id = parse_int(request.query_params, "academic_year")
        department_id = parse_int(request.query_params, "department")
        ramadan = calendar_services.ramadan_period(day, year_id) if day else None
        start, end = department_settings_services.effective_break(department_id, year_id)
        return Response(
            {
                "slots": slot_grid(day, year_id, department_id),
                "grid": "RAMADAN" if ramadan else "NORMAL",
                "date": day.isoformat() if day else None,
                "lunch_break": {"start": start, "end": end},
                "week_days": ["DIM", "LUN", "MAR", "MER", "JEU"],
            }
        )


# --------------------------------------------------------------------------- M0 parametrage du departement
class DepartmentSettingsView(APIView):
    """CDC M0 / RG-02 / RG-15 / RG-18 : parametrage du departement par N1.

    Lecture ouverte a tout utilisateur authentifie (l'EDT en depend) ;
    ecriture reservee a N1 de ce departement (ou N2/N3/superuser).
    """

    permission_classes = [IsActiveAuthenticated]

    def _scope(self, request):
        department_id = parse_int(request.query_params if request.method == "GET" else request.data, "department")
        year_id = parse_int(request.query_params if request.method == "GET" else request.data, "academic_year")
        if not department_id or not year_id:
            raise ValidationError({"department": ["department et academic_year sont obligatoires."]})
        department = Department.objects.filter(pk=department_id).select_related("faculty").first()
        if department is None:
            raise ValidationError({"department": ["Departement introuvable."]})
        year = AcademicYear.objects.filter(pk=year_id).first()
        if year is None:
            raise ValidationError({"academic_year": ["Annee academique introuvable."]})
        return department, year

    def get(self, request):
        ensure_reader(request.user)
        department, year = self._scope(request)
        return Response(department_settings_services.payload(department, year))

    def put(self, request):
        department, year = self._scope(request)
        department_settings_services.upsert(
            actor=request.user, department=department, academic_year=year, data=request.data, request=request
        )
        return Response(department_settings_services.payload(department, year))


# --------------------------------------------------------------------------- RG-21 / E-10 choix de l'etudiant endette
class DebtSessionChoiceView(APIView):
    """CDC RG-21 / E-10 : choix de l'etudiant endette en cas de chevauchement.

    Accessible a l'etudiant concerne (son propre choix) ou a un chef de son
    perimetre (N1/N2/N3) ; pas de roles distincts, l'acces est verifie par
    inscription en dette (``debt_choices.services.ensure_can_view/choose``).
    """

    permission_classes = [IsActiveAuthenticated]

    def _debt(self, request, pk) -> DebtEnrollment:
        debt = DebtEnrollment.objects.select_related(
            "student", "module__teaching_unit__program__department__faculty", "original_program"
        ).filter(pk=pk).first()
        if debt is None:
            raise ValidationError({"debt_enrollment": ["Inscription en dette introuvable."]})
        return debt

    def get(self, request, pk):
        debt = self._debt(request, pk)
        debt_choice_services.ensure_can_view(request.user, debt)
        return Response(debt_choice_services.payload(debt))

    def post(self, request, pk):
        debt = self._debt(request, pk)
        session_id = request.data.get("session")
        if not session_id:
            raise ValidationError({"session": ["Ce champ est obligatoire."]})
        debt_choice_services.choose(actor=request.user, debt=debt, session_id=int(session_id), request=request)
        return Response(debt_choice_services.payload(debt))


class MyDebtChoicesView(APIView):
    """CDC RG-21 / E-10 : mes inscriptions en dette ayant un chevauchement a choisir."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        debts = DebtEnrollment.objects.filter(student=request.user).select_related(
            "module__teaching_unit__program", "original_program"
        )
        return Response([debt_choice_services.payload(debt) for debt in debts])


class CalendarListCreateView(APIView):
    """CDC M1 : jours feries, vacances et periodes de Ramadan."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_reader(request.user)
        year_id = parse_int(request.query_params, "academic_year")
        entries = calendar_services.entries(year_id)
        return Response(
            {
                "count": entries.count(),
                "results": CalendarEntrySerializer(entries[:500], many=True).data,
            }
        )

    def post(self, request):
        body = CalendarEntryWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        if data.get("academic_year") is None:
            raise ValidationError({"academic_year": ["L'annee academique est obligatoire."]})
        entry = calendar_services.create_entry(actor=request.user, data=data, request=request)
        return Response(CalendarEntrySerializer(entry).data, status=status.HTTP_201_CREATED)


class CalendarDetailView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def put(self, request, pk):
        body = CalendarEntryWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        entry = calendar_services.update_entry(
            actor=request.user, entry_id=pk, data=dict(body.validated_data), request=request
        )
        return Response(CalendarEntrySerializer(entry).data)

    def delete(self, request, pk):
        calendar_services.delete_entry(actor=request.user, entry_id=pk, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- M3 absences enseignants
class TeacherAbsenceListView(APIView):
    """CDC M3 / TB-02 : absences du perimetre (N1) ou les siennes (A2)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *ADMIN_ROLES))):
            raise PermissionDeniedError("Action reservee aux enseignants et responsables.")
        data = absence_services.dashboard(user=user)
        return Response(
            {
                "counts": data["counts"],
                "open_count": data["open_count"],
                "count": len(data["results"]),
                "results": TeacherAbsenceSerializer(data["results"], many=True).data,
            }
        )


class SessionAbsenceDeclareView(APIView):
    """L'enseignant (ou N1) declare une absence avant la seance."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        user = request.user
        if not (is_superuser(user) or has_role(user, (TEACHER, *ADMIN_ROLES))):
            raise PermissionDeniedError("Action reservee aux enseignants et responsables.")
        body = AbsenceReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        absence = absence_services.declare_absence(
            actor=user,
            session=visible_session(request, pk),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(TeacherAbsenceSerializer(absence).data, status=status.HTTP_201_CREATED)


class TeacherAbsenceDetailView(APIView):
    permission_classes = [IsActiveAuthenticated]

    def _absence(self, request, pk):
        absence = get_object_or_404(absence_services.visible_absences(request.user), pk=pk)
        return absence

    def post(self, request, pk):
        """Regularisation par l'enseignant (oubli d'ouverture de la presence)."""
        body = AbsenceReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        absence = absence_services.regularize_absence(
            actor=request.user,
            absence=self._absence(request, pk),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(TeacherAbsenceSerializer(absence).data)


class TeacherAbsenceDecisionView(APIView):
    """N1 confirme (annule la seance) ou leve l'absence."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk):
        ensure_admin(request.user)
        body = AbsenceDecisionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        absence = get_object_or_404(absence_services.visible_absences(request.user), pk=pk)
        absence = absence_services.decide_absence(
            actor=request.user,
            absence=absence,
            confirm=body.validated_data["action"] == "CONFIRM",
            reason=body.validated_data.get("reason", ""),
            request=request,
        )
        return Response(TeacherAbsenceSerializer(absence).data)


# --------------------------------------------------------------------------- M5 / M6 rapports
class _ReportView(APIView):
    """Periode commune aux rapports (date_from / date_to obligatoires)."""

    permission_classes = [IsActiveAuthenticated]

    def period(self, request):
        params = request.query_params
        date_from = parse_date(params, "date_from", required=True)
        date_to = parse_date(params, "date_to", required=True)
        return date_from, date_to


class RoomOccupancyView(_ReportView):
    """TB-04 / M5 : taux d'occupation des salles du perimetre."""

    def get(self, request):
        date_from, date_to = self.period(request)
        department = parse_int(request.query_params, "department")
        return Response(
            report_services.room_occupancy(
                user=request.user, date_from=date_from, date_to=date_to, department_id=department
            )
        )


class TeacherWorkloadView(_ReportView):
    """M5 / RG-15 : charge hebdomadaire, reference par grade, sous/surcharge."""

    def get(self, request):
        date_from, date_to = self.period(request)
        return Response(report_services.teacher_workload(user=request.user, date_from=date_from, date_to=date_to))


class FacultyComparisonView(_ReportView):
    """TB-05 : comparaison des departements du perimetre."""

    def get(self, request):
        date_from, date_to = self.period(request)
        return Response(report_services.faculty_comparison(user=request.user, date_from=date_from, date_to=date_to))


class TimetablePdfView(_ReportView):
    """M5 : emploi du temps PDF par specialite ou par enseignant."""

    content_negotiation_class = _AnyAcceptNegotiation

    def get(self, request):
        date_from, date_to = self.period(request)
        title, payload = report_services.timetable_pdf(
            user=request.user,
            date_from=date_from,
            date_to=date_to,
            program_id=parse_int(request.query_params, "program"),
            teacher_id=parse_int(request.query_params, "teacher"),
            semester_id=parse_int(request.query_params, "semester"),
            academic_year_id=parse_int(request.query_params, "academic_year"),
            department_id=parse_int(request.query_params, "department"),
            level=parse_int(request.query_params, "level"),
            group_label=request.query_params.get("group_label"),
        )
        return _pdf_response(title, payload)


class OccupancyPdfView(_ReportView):
    content_negotiation_class = _AnyAcceptNegotiation

    def get(self, request):
        date_from, date_to = self.period(request)
        title, payload = report_services.occupancy_pdf(user=request.user, date_from=date_from, date_to=date_to)
        return _pdf_response(title, payload)


class WorkloadPdfView(_ReportView):
    content_negotiation_class = _AnyAcceptNegotiation

    def get(self, request):
        date_from, date_to = self.period(request)
        title, payload = report_services.workload_pdf(user=request.user, date_from=date_from, date_to=date_to)
        return _pdf_response(title, payload)


def _pdf_response(title: str, payload: bytes) -> HttpResponse:
    response = HttpResponse(payload, content_type="application/pdf")
    filename = title.lower().replace(" ", "-").replace("'", "")[:60]
    response["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
    return response

