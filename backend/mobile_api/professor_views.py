"""Endpoints de l'espace professeur (A2) du portail mobile."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from authorization.permissions import IsActiveAuthenticated
from core.exceptions import NotFoundError, PermissionDeniedError
from schedule.models import ScheduleSession

from .services import (
    attendance_history,
    attendance_session_for,
    broadcast_announcement,
    create_schedule_request,
    decide_schedule_request,
    declare_absence,
    open_rollcall,
    pending_rollcalls,
    professor_profile,
    rollcall_payload,
    schedule_payload,
    schedule_requests_for,
    teaching_sessions,
    toggle_attendance,
)


def ensure_teacher(user) -> None:
    """Le portail professeur est strictement réservé au rôle A2 (ou N3)."""
    if not (user.has_any_role("A2") or user.is_superuser):
        raise PermissionDeniedError(
            "هذه الواجهة مخصصة لفضاء الأستاذ (A2) فقط."
        )


def get_session(user, pk: int) -> ScheduleSession:
    session = (
        ScheduleSession.objects.select_related(
            "module__teaching_unit__program", "program", "room", "teacher"
        )
        .filter(pk=pk)
        .first()
    )
    if session is None:
        raise NotFoundError("الحصة المطلوبة غير موجودة.")
    if not (
        session.teacher_id == user.pk or getattr(user, "is_superuser", False)
    ):
        raise PermissionDeniedError("هذه الحصة ليست ضمن جدولك.")
    return session


class ProfessorScheduleView(APIView):
    """« أين، من، ومتى » : séances enseignées et alertes de kachf el-ghiyab."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_teacher(request.user)
        alerts = pending_rollcalls(request.user)
        sessions = [
            schedule_payload(session)
            for session in teaching_sessions(request.user)
        ]
        return Response(
            {
                "professor": professor_profile(request.user),
                "count": len(sessions),
                "sessions": sessions,
                "deadlines": alerts,
            }
        )


class ProfessorQrStartView(APIView):
    """Ouvre le kachf el-ghiyab du groupe (« الفوج الذي يدرسه ») et le QR."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk: int):
        ensure_teacher(request.user)
        session = get_session(request.user, pk)
        sheet = open_rollcall(request.user, session, request=request)
        return Response(
            rollcall_payload(session, sheet), status=status.HTTP_201_CREATED
        )


class ProfessorRollCallView(APIView):
    """Liste d'appel du groupe (Présent / Absent) + jeton QR courant."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request, pk: int):
        ensure_teacher(request.user)
        session = get_session(request.user, pk)
        sheet = attendance_session_for(session)
        if sheet is None:
            raise NotFoundError(
                "لم يتم فتح كشف الغياب لهذه الحصة بعد."
            )
        return Response(rollcall_payload(session, sheet))

    def post(self, request, pk: int):
        ensure_teacher(request.user)
        session = get_session(request.user, pk)
        payload = toggle_attendance(
            request.user,
            session,
            status=str(request.data.get("status") or "").upper(),
            student_id=request.data.get("student_id"),
            matricule=request.data.get("matricule"),
            request=request,
        )
        return Response(payload)


class ProfessorAttendanceHistoryView(APIView):
    """Historique des feuilles d'appel du professeur, par groupe."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_teacher(request.user)
        sheets = attendance_history(request.user)
        return Response({"count": len(sheets), "sheets": sheets})


class ProfessorDeadlinesView(APIView):
    """Alertes du délai 15 minutes + 5 minutes pour l'appel en cours."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_teacher(request.user)
        alerts = pending_rollcalls(request.user)
        return Response({"count": len(alerts), "alerts": alerts})


class ProfessorAnnouncementView(APIView):
    """Feature #1 — annonce instantanée ciblée à un groupe / une section."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        ensure_teacher(request.user)
        result = broadcast_announcement(
            request.user, request.data, request=request
        )
        return Response(result, status=status.HTTP_201_CREATED)


def ensure_requests_reader(user) -> None:
    """Enseignant (A2) ou pilotage (N1/N2/N3) : lecture des demandes."""
    if not (
        user.has_any_role("A2", "N1", "N2", "N3") or user.is_superuser
    ):
        raise PermissionDeniedError(
            "هذه الواجهة مخصصة للأستاذ (A2) أو رئيس القسم (N1)."
        )


class ProfessorScheduleRequestView(APIView):
    """Feature #2 — rattrapage / changement de salle soumis au département."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_requests_reader(request.user)
        rows = schedule_requests_for(request.user)
        return Response({"count": len(rows), "requests": rows})

    def post(self, request):
        ensure_teacher(request.user)
        result = create_schedule_request(
            request.user, request.data, request=request
        )
        return Response(result, status=status.HTTP_201_CREATED)


class ProfessorScheduleRequestDecisionView(APIView):
    """Décision N1 : approbation (mise à jour du planning) ou refus."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request, pk: int):
        ensure_requests_reader(request.user)
        result = decide_schedule_request(
            request.user,
            pk,
            action=str(request.data.get("action") or ""),
            reason=str(request.data.get("reason") or ""),
            request=request,
        )
        return Response(result)


class ProfessorAbsenceDeclarationView(APIView):
    """Feature #3 — déclaration anticipée d'absence (administration + groupe)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        ensure_teacher(request.user)
        result = declare_absence(request.user, request.data, request=request)
        return Response(result, status=status.HTTP_201_CREATED)
