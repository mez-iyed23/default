"""Endpoints de l'espace étudiant (A1) du portail mobile."""

from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from attendance.services import attendance as attendance_service
from authorization.permissions import IsActiveAuthenticated
from core.exceptions import PermissionDeniedError

from .services import (
    absences_payload,
    grades_payload,
    student_profile,
)
from .views import academic_context, parse_day, student_modules, week_payload, week_sessions


def ensure_student(user) -> None:
    """Le portail étudiant est strictement réservé au rôle A1."""
    if not user.has_any_role("A1"):
        raise PermissionDeniedError(
            "هذه الواجهة مخصصة لفضاء الطالب (A1) فقط."
        )


class StudentProfileView(APIView):
    """Profil complet de l'étudiant (identité + spécialité/niveau/section/groupe)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_student(request.user)
        academic = academic_context(request.user)
        return Response(
            {
                "profile": student_profile(request.user),
                "academic": academic,
                "modules": [
                    {
                        "id": module.pk,
                        "code": module.code,
                        "name": module.name,
                        "full_code": module.full_code,
                    }
                    for module in student_modules(request.user)
                ],
            }
        )


class StudentTimetableView(APIView):
    """Emploi du temps hebdomadaire (CM, TD, TP, EMD) du groupe de l'étudiant."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_student(request.user)
        day = parse_day(request.query_params.get("date"))
        queryset, monday, sunday, level_applied = week_sessions(
            request.user, day
        )
        payload = week_payload(list(queryset), monday, sunday, level_applied)
        payload["academic"] = academic_context(request.user)
        return Response(payload)


class StudentGradesView(APIView):
    """Notes module par module — **lecture seule**, aucune écriture montée."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_student(request.user)
        return Response(grades_payload(request.user))


class StudentAbsencesView(APIView):
    """Compteurs d'absences justifiées / non justifiées et seuil d'exclusion."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        ensure_student(request.user)
        return Response(absences_payload(request.user))


class StudentScanView(APIView):
    """Pointage QR : valide le jeton du professeur et marque PRESENT."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        ensure_student(request.user)
        if request.FILES:
            return Response(
                {"detail": "المسح يتم بالكاميرا مباشرة، لا يُقبل ملف."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        token = str(request.data.get("token") or "").strip()
        if not token:
            return Response(
                {"detail": "رمز QR مطلوب."}, status=status.HTTP_400_BAD_REQUEST
            )
        result = attendance_service.scan_qr(
            request.user, token, request=request
        )
        result["message"] = "تم تسجيل حضورك بنجاح."
        return Response(result, status=status.HTTP_201_CREATED)
