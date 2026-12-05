"""Endpoints REST consommés par l'application mobile Flutter.

Aucun modèle ni règle métier n'est dupliqué ici : les vues s'appuient sur les
services et permissions existants du socle P1 et des modules M1/M2/M3.

Règle absolue conservée : **aucune** écriture de note n'est exposée. Seuls
l'authentification, le profil, l'emploi du temps, la présence QR, les
justificatifs, les ressources et les notifications sont accessibles.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from academic_structure.models import Module, StudentEnrollment
from access_control.models import Enrollment as StudentGroupEnrollment
from attendance.models import AbsenceCounter, AttendanceSession
from attendance.permissions import is_staff_authority, scope_program_ids
from attendance.services import attendance as attendance_service
from attendance.services.alerts import thresholds
from attendance.services.justifications import submit as submit_justification
from authorization.permissions import IsActiveAuthenticated
from authorization.services import active_grants, role_codes_for
from notifications.services import unread_count
from schedule.constants import SessionStatus
from schedule.models import ScheduleSession
from schedule.permissions import visible_sessions
from schedule.timetable.services import base_queryset
from uploads.models import Resource

from .serializers import compact_session

ROLE_LABELS = {
    "A1": "Étudiant",
    "A2": "Enseignant",
    "A3": "Appui technique",
    "N1": "Chef de département",
    "N2": "Faculté",
    "N3": "Rectorat",
}

#: Une séance annulée reste visible si elle avait été publiée.
PUBLISHED_STATUSES = (SessionStatus.PUBLISHED, SessionStatus.CANCELLED)
EXAM_KEYWORDS = ("emd", "examen", "exam")


# ---------------------------------------------------------------------------
# Contexte académique de l'utilisateur
# ---------------------------------------------------------------------------
def _level_label(level: int) -> str:
    return f"{level}e année" if level > 1 else "1re année"


def academic_context(user) -> dict | None:
    """Profil académique de l'étudiant (parcours, niveau, section, groupe).

    ``section`` n'existe pas comme colonne : elle est dérivée du code du
    parcours et du niveau (``GL-3``), ce qui correspond à la section affichée
    sur le portail. Le groupe provient des groupes de modules
    (``access_control.Enrollment``).
    """
    enrollment = (
        StudentEnrollment.objects.filter(
            student=user, status=StudentEnrollment.Status.ACTIVE
        )
        .select_related("program__department", "academic_year")
        .order_by("-academic_year__start_date")
        .first()
    )
    if enrollment is None:
        return None

    program = enrollment.program
    group_names = list(
        StudentGroupEnrollment.objects.filter(etudiant=user)
        .select_related("groupe__module")
        .values_list("groupe__nom", flat=True)
    )
    ordered_groups = [name for name, _ in Counter(group_names).most_common()]
    primary_group = ordered_groups[0] if ordered_groups else ""

    return {
        "specialty": program.name,
        "specialty_code": program.code,
        "level": enrollment.level,
        "level_label": _level_label(enrollment.level),
        "section": f"{program.code}-{enrollment.level}",
        "group": primary_group,
        "groups": ordered_groups,
        "academic_year": enrollment.academic_year.label,
        "academic_year_id": enrollment.academic_year_id,
        "department": program.department.name,
        "program_id": program.pk,
        "enrollment_status": enrollment.status,
    }


def student_modules(user) -> list[Module]:
    """Modules du parcours actif de l'étudiant."""
    enrollment = (
        StudentEnrollment.objects.filter(
            student=user, status=StudentEnrollment.Status.ACTIVE
        )
        .order_by("-academic_year__start_date")
        .first()
    )
    if enrollment is None:
        return []
    return list(
        Module.objects.filter(teaching_unit__program_id=enrollment.program_id)
        .select_related("teaching_unit")
        .order_by("code")
    )


def user_payload(user) -> dict:
    codes = sorted(role_codes_for(user))
    primary = codes[0] if codes else ""
    labels = []
    for grant in active_grants(user).select_related("role"):
        label = ROLE_LABELS.get(grant.role.code)
        if label and label not in labels:
            labels.append(label)
    return {
        "id": user.pk,
        "matricule": user.matricule,
        "full_name": user.nom_complet,
        "email": user.email,
        "roles": codes,
        "role": primary,
        "role_label": labels[0] if labels else "",
        "role_labels": labels,
    }


# ---------------------------------------------------------------------------
# Emploi du temps
# ---------------------------------------------------------------------------
def _normalised_group(name: str) -> str:
    """Les sous-groupes M1 sont stockés sans séparateurs (``Groupe1``)."""
    return "".join(char for char in name if char.isalnum() or char in "-_")


def group_filter(groups) -> Q:
    """Séances de la promotion entière ou d'un des sous-groupes de l'étudiant."""
    variants = sorted({name for name in groups if name})
    variants += [_normalised_group(name) for name in variants]
    condition = Q(group_label="")
    if variants:
        condition |= Q(group_label__in=sorted(set(variants)))
    return condition


def _student_sessions(user, academic: dict):
    """Séances publiées du parcours, du niveau et du groupe de l'étudiant."""
    queryset = (
        base_queryset()
        .filter(
            program_id=academic["program_id"],
            academic_year_id=academic["academic_year_id"],
            status__in=PUBLISHED_STATUSES,
        )
        .filter(group_filter(academic["groups"]))
    )
    return queryset


def week_sessions(user, day: date):
    """Séances de la semaine visibles par l'utilisateur.

    Retourne ``(queryset, monday, sunday, level_applied)``. Le niveau n'est
    ignoré que si la base ne contient aucune séance pour ce niveau sur la
    semaine : les données de démonstration importées de l'ancien emploi du
    temps portent un niveau différent de celui des inscriptions.
    """
    monday = day - timedelta(days=day.weekday())
    sunday = monday + timedelta(days=6)
    academic = academic_context(user)

    if academic is None:
        queryset = visible_sessions(base_queryset(), user).filter(
            date__gte=monday, date__lte=sunday
        )
        return queryset.order_by("date", "start_time", "pk"), monday, sunday, True

    sessions = _student_sessions(user, academic)
    week = sessions.filter(date__gte=monday, date__lte=sunday)
    level_applied = True
    filtered = week.filter(level=academic["level"])
    if not filtered.exists() and week.exists():
        filtered = week
        level_applied = False
    return filtered.order_by("date", "start_time", "pk"), monday, sunday, level_applied


def week_payload(queryset, monday: date, sunday: date, level_applied: bool) -> dict:
    days = {monday + timedelta(days=offset): [] for offset in range(7)}
    for session in queryset:
        if session.date in days:
            days[session.date].append(compact_session(session))
    return {
        "week_start": monday.isoformat(),
        "week_end": sunday.isoformat(),
        "count": sum(len(items) for items in days.values()),
        "level_applied": level_applied,
        "days": [
            {
                "date": current.isoformat(),
                "weekday": current.isoweekday(),
                "sessions": items,
            }
            for current, items in days.items()
        ],
    }


def parse_day(raw: str | None) -> date:
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    return timezone.localdate()


# ---------------------------------------------------------------------------
# Profil et tableau de bord
# ---------------------------------------------------------------------------
class MobileProfileView(APIView):
    """Profil complet : identité, rôle, spécialité, niveau, section, groupe."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        academic = academic_context(user)
        modules = student_modules(user)
        return Response(
            {
                "user": user_payload(user),
                "academic": academic,
                "modules": [
                    {
                        "id": module.pk,
                        "code": module.code,
                        "name": module.name,
                        "credits": module.credits,
                        "full_code": module.full_code,
                    }
                    for module in modules
                ],
                "unread": unread_count(user),
            }
        )


class MobileDashboardView(APIView):
    """Compteurs du tableau de bord affiché sur l'écran principal."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        academic = academic_context(user)
        counters = list(
            AbsenceCounter.objects.filter(student=user).select_related("module")
        )
        limit = thresholds()["MAX_UNJUSTIFIED"]
        debts = [counter for counter in counters if counter.unjustified_count >= limit]

        sessions_today, _, _, _ = week_sessions(user, timezone.localdate())
        today = timezone.localdate()
        today_count = sum(1 for session in sessions_today if session.date == today)

        resources = 0
        if academic is not None:
            resources = (
                Resource.objects.filter(
                    module__teaching_unit__program_id=academic["program_id"]
                )
                .filter(
                    Q(disponible_a_partir_de__isnull=True)
                    | Q(disponible_a_partir_de__lte=timezone.now())
                )
                .count()
            )

        return Response(
            {
                "academic": academic,
                "modules": len(student_modules(user)) if academic else 0,
                "unread": unread_count(user),
                "sessions_today": today_count,
                "absences": {
                    "total": sum(counter.absent_count for counter in counters),
                    "unjustified": sum(
                        counter.unjustified_count for counter in counters
                    ),
                    "pending": sum(counter.pending_count for counter in counters),
                },
                "debts": len(debts),
                "resources": resources,
            }
        )


# ---------------------------------------------------------------------------
# Emploi du temps et examens
# ---------------------------------------------------------------------------
class MobileScheduleView(APIView):
    """Emploi du temps de la semaine, filtré spécialité/niveau/section/groupe."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        day = parse_day(request.query_params.get("date"))
        queryset, monday, sunday, level_applied = week_sessions(request.user, day)
        payload = week_payload(list(queryset), monday, sunday, level_applied)
        payload["academic"] = academic_context(request.user)
        return Response(payload)


class MobileExamsView(APIView):
    """Examens (EMD) de la spécialité : séances dont la remarque ou le type
    mentionne un examen. Liste vide tant qu'aucun examen n'est enregistré."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        academic = academic_context(request.user)
        if academic is not None:
            queryset = _student_sessions(request.user, academic)
        else:
            queryset = visible_sessions(base_queryset(), request.user)

        exams = []
        for session in queryset.order_by("date", "start_time"):
            haystack = f"{session.session_type} {session.notes}".lower()
            if any(keyword in haystack for keyword in EXAM_KEYWORDS):
                exams.append(compact_session(session))

        return Response({"count": len(exams), "academic": academic, "exams": exams})


# ---------------------------------------------------------------------------
# Absences, dettes et ressources
# ---------------------------------------------------------------------------
class MobileAbsencesView(APIView):
    """Compteurs d'absences par module (justifiées / non justifiées)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        limits = thresholds()
        counters = (
            AbsenceCounter.objects.filter(student=request.user)
            .select_related("module")
            .order_by("-unjustified_count", "module__code")
        )
        payload = []
        for counter in counters:
            payload.append(
                {
                    "module_id": counter.module_id,
                    "module_code": counter.module.code,
                    "module_name": counter.module.name,
                    "total_sessions": counter.total_sessions,
                    "present_count": counter.present_count,
                    "absent_count": counter.absent_count,
                    "justified_count": counter.justified_count,
                    "unjustified_count": counter.unjustified_count,
                    "pending_count": counter.pending_count,
                    "attendance_rate": float(counter.attendance_rate),
                    "absence_rate": float(counter.absence_rate),
                    "threshold": limits["MAX_UNJUSTIFIED"],
                    "threshold_reached": counter.unjustified_count
                    >= limits["MAX_UNJUSTIFIED"],
                }
            )
        return Response(
            {
                "count": len(payload),
                "threshold": limits["MAX_UNJUSTIFIED"],
                "counters": payload,
            }
        )


class MobileDebtsView(APIView):
    """Modules en dette : non-justifiées au-delà du seuil d'exclusion."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        limit = thresholds()["MAX_UNJUSTIFIED"]
        counters = (
            AbsenceCounter.objects.filter(
                student=request.user, unjustified_count__gte=limit
            )
            .select_related("module")
            .order_by("-unjustified_count")
        )
        debts = [
            {
                "module_id": counter.module_id,
                "module_code": counter.module.code,
                "module_name": counter.module.name,
                "unjustified_count": counter.unjustified_count,
                "justified_count": counter.justified_count,
                "threshold": limit,
                "overlap": counter.unjustified_count - limit,
            }
            for counter in counters
        ]
        return Response({"count": len(debts), "threshold": limit, "debts": debts})


class MobileResourcesView(APIView):
    """Ressources pédagogiques des modules de l'étudiant."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        academic = academic_context(request.user)
        if academic is None:
            return Response({"count": 0, "resources": []})

        queryset = (
            Resource.objects.filter(
                module__teaching_unit__program_id=academic["program_id"]
            )
            .filter(
                Q(disponible_a_partir_de__isnull=True)
                | Q(disponible_a_partir_de__lte=timezone.now())
            )
            .select_related("module", "categorie")
            .prefetch_related("versions")
            .order_by("-est_epingle", "-created_at")
        )

        resources = []
        for resource in queryset:
            version = resource.version_actuelle
            file_url = ""
            if version is not None and version.fichier:
                try:
                    file_url = request.build_absolute_uri(version.fichier.url)
                except ValueError:
                    file_url = ""
            resources.append(
                {
                    "id": resource.pk,
                    "title": resource.titre,
                    "description": resource.description,
                    "module": resource.module.name,
                    "module_code": resource.module.code,
                    "category": resource.categorie.nom,
                    "pinned": resource.est_epingle,
                    "version": version.version_number if version else 0,
                    "extension": version.extension if version else "",
                    "size": version.taille if version else 0,
                    "file_url": file_url,
                    "created_at": resource.created_at,
                }
            )
        return Response({"count": len(resources), "resources": resources})


# ---------------------------------------------------------------------------
# Justificatifs
# ---------------------------------------------------------------------------
class MobileJustificationListView(APIView):
    """Justificatifs déposés par l'étudiant connecté."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        from attendance.models import Justification

        queryset = (
            Justification.objects.filter(student=request.user)
            .select_related("record__attendance_session__module")
            .order_by("-submitted_at")
        )
        payload = []
        for justification in queryset:
            session = justification.record.attendance_session
            payload.append(
                {
                    "id": justification.pk,
                    "record_id": justification.record_id,
                    "module_name": session.module_label,
                    "reason": justification.reason,
                    "status": justification.status,
                    "submitted_at": justification.submitted_at,
                    "deadline_at": justification.deadline_at,
                }
            )
        return Response({"count": len(payload), "justifications": payload})


class MobileJustificationSubmitView(APIView):
    """Dépôt d'un justificatif (motif texte, document facultatif)."""

    permission_classes = [IsActiveAuthenticated]

    def post(self, request):
        record_id = request.data.get("record_id")
        if record_id in (None, ""):
            return Response(
                {"detail": "La référence de l'absence est obligatoire."}, status=400
            )
        justification = submit_justification(
            student=request.user,
            record_id=int(record_id),
            reason=str(request.data.get("reason", "")),
            document=request.FILES.get("document"),
            request=request,
        )
        return Response(
            {
                "id": justification.pk,
                "record_id": justification.record_id,
                "status": justification.status,
            },
            status=201,
        )


# ---------------------------------------------------------------------------
# Pilotage (enseignant et chef de département)
# ---------------------------------------------------------------------------
class MobileAttendanceSheetsView(APIView):
    """Feuilles de présence avec listes présents / absents (A2, N1-N3)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        queryset = AttendanceSession.objects.select_related("module", "teacher")

        codes = role_codes_for(user)
        if "A2" in codes:
            queryset = queryset.filter(teacher=user)
        elif is_staff_authority(user):
            program_ids = scope_program_ids(user)
            if program_ids is not None:
                queryset = queryset.filter(program_id__in=program_ids)
        else:
            return Response({"detail": "Accès refusé."}, status=403)

        sheets = []
        for session in queryset.order_by("-session_date", "-pk")[:50]:
            roster = attendance_service.roster_status(session)
            present = [
                {"matricule": item["matricule"], "name": item["name"]}
                for item in roster
                if item.get("status") == "PRESENT"
            ]
            absent = [
                {"matricule": item["matricule"], "name": item["name"]}
                for item in roster
                if item.get("status") != "PRESENT"
            ]
            sheets.append(
                {
                    "id": session.pk,
                    "module_label": session.module_label,
                    "group_label": session.group_label,
                    "teacher_name": session.teacher.nom_complet
                    if session.teacher
                    else "",
                    "session_date": session.session_date,
                    "is_open": session.is_open,
                    "qr_active": session.qr_active,
                    "registered": len(present),
                    "present": present,
                    "absent": absent,
                }
            )
        return Response({"count": len(sheets), "sheets": sheets})


class MobileDepartmentStatsView(APIView):
    """Statistiques agrégées du département (N1) ou de la faculté (N2/N3)."""

    permission_classes = [IsActiveAuthenticated]

    def get(self, request):
        user = request.user
        if not is_staff_authority(user):
            return Response({"detail": "Accès refusé."}, status=403)

        program_ids = scope_program_ids(user)
        sessions = AttendanceSession.objects.all()
        counters = AbsenceCounter.objects.all()
        enrollments = StudentEnrollment.objects.filter(
            status=StudentEnrollment.Status.ACTIVE
        )
        if program_ids is not None:
            sessions = sessions.filter(program_id__in=program_ids)
            counters = counters.filter(program_id__in=program_ids)
            enrollments = enrollments.filter(program_id__in=program_ids)

        return Response(
            {
                "sessions": sessions.count(),
                "open_sessions": sessions.filter(status="OPEN").count(),
                "students": enrollments.count(),
                "absences": sum(counter.absent_count for counter in counters),
                "unjustified": sum(counter.unjustified_count for counter in counters),
                "threshold": thresholds()["MAX_UNJUSTIFIED"],
            }
        )
