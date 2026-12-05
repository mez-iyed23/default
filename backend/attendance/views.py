"""API REST du module presences (P3).

Montee sous ``/api/v1/attendance/`` par le routeur partage. Toutes les
decisions d'acces reposent sur les roles P1 (A1, A2, N1, N2, N3) et les
services ``authorization`` ; les donnees academiques viennent de
``academic_structure``.
"""
from __future__ import annotations

from datetime import date

from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from academic_structure.models import Module, TeachingAssignment

from .constants import AttendanceStatus, Role
from .models import (
    AbsenceCounter,
    AttendanceAlert,
    AttendanceRecord,
    AttendanceSession,
    ExclusionCase,
    Justification,
    ProgresSync,
)
from .permissions import (
    REVIEW_ROLES,
    STAFF_ROLES,
    IsDepartment,
    IsFaculty,
    IsReportReader,
    IsStudent,
    display_name,
    has_role,
    has_scoped_role,
    is_staff_authority,
    scope_module_ids,
    scope_program_ids,
)
from .serializers import (
    AbsenceCounterSerializer,
    AttendanceAlertSerializer,
    AttendanceRecordSerializer,
    AttendanceSessionSerializer,
    BulkMarkSerializer,
    DecisionSerializer,
    ExclusionCaseSerializer,
    ExclusionCreateSerializer,
    JustificationSerializer,
    MarkSerializer,
    ModuleAbsencePolicySerializer,
    ProgresSyncSerializer,
    QrScanSerializer,
    ReportDecisionSerializer,
    SessionCreateSerializer,
)
from .services import alerts as alerts_service
from .services import attendance as attendance_service
from .services import exclusion as exclusion_service
from .services import justifications as justification_service
from .services import policy as policy_service
from .services import progres as progres_service
from .services import reports as reports_service

SESSION_QUERYSET = AttendanceSession.objects.select_related(
    "module", "program", "academic_year", "teacher"
)


def _get_session(pk: int) -> AttendanceSession:
    return get_object_or_404(SESSION_QUERYSET, pk=pk)


def _get_justification(pk: int) -> Justification:
    return get_object_or_404(
        Justification.objects.select_related(
            "record__attendance_session__module",
            "record__attendance_session__program",
            "student",
        ),
        pk=pk,
    )


def _parse_date(value: str | None, name: str = "date"):
    """Date ISO optionnelle ; une valeur invalide est une erreur 400 explicite."""
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValidationError({name: ["Date invalide (format attendu : AAAA-MM-JJ)."]})


MAX_DB_INT = 2**63 - 1


def _int_param(params, *names: str) -> int | None:
    """Premier parametre entier present parmi ``names`` (400 si non numerique).

    Auparavant ``?module_id=abc`` remontait jusqu'a l'ORM et produisait une
    erreur 500.
    """
    for name in names:
        raw = params.get(name)
        if raw in (None, ""):
            continue
        try:
            value = int(str(raw).strip())
        except (TypeError, ValueError):
            raise ValidationError({name: ["Identifiant numerique attendu."]})
        # Borne bigint : au-dela, PostgreSQL leverait une DataError (500).
        if value < 0 or value > MAX_DB_INT:
            raise ValidationError({name: ["Identifiant numerique attendu."]})
        return value
    return None


def _forbidden(message: str) -> Response:
    return Response({"detail": message}, status=status.HTTP_403_FORBIDDEN)


class SessionListCreateView(APIView):
    """Feuilles de presence visibles par l'utilisateur / ouverture."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = SESSION_QUERYSET
        if has_role(request.user, Role.STUDENT):
            return _forbidden("Acces reserve aux enseignants et au pilotage.")
        if is_staff_authority(request.user):
            program_ids = scope_program_ids(request.user)
            if program_ids is not None:
                queryset = queryset.filter(program_id__in=program_ids)
        elif has_role(request.user, Role.TEACHER):
            queryset = queryset.filter(teacher=request.user)
        else:
            return _forbidden("Acces reserve aux enseignants et au pilotage.")

        params = request.query_params
        module_id = _int_param(params, "module_id")
        program_id = _int_param(params, "program_id", "group_id")
        level = _int_param(params, "level")
        academic_year_id = _int_param(params, "academic_year")
        if module_id is not None:
            queryset = queryset.filter(module_id=module_id)
        if program_id is not None:
            queryset = queryset.filter(program_id=program_id)
        if level is not None:
            queryset = queryset.filter(level=level)
        if academic_year_id is not None:
            queryset = queryset.filter(academic_year_id=academic_year_id)
        if params.get("status"):
            queryset = queryset.filter(status=str(params["status"]).upper())
        date_from = _parse_date(params.get("date_from"), "date_from")
        date_to = _parse_date(params.get("date_to"), "date_to")
        if date_from:
            queryset = queryset.filter(session_date__gte=date_from)
        if date_to:
            queryset = queryset.filter(session_date__lte=date_to)

        return Response(AttendanceSessionSerializer(queryset[:200], many=True).data)

    def post(self, request):
        if not has_role(request.user, Role.TEACHER, Role.N3):
            return _forbidden("Seul un enseignant affecte peut ouvrir une feuille.")
        serializer = SessionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        academic_year = data.pop("academic_year", None)
        student_ids = data.pop("student_ids", None)
        session = attendance_service.open_session(
            teacher=request.user,
            academic_year=academic_year,
            student_ids=student_ids,
            **data,
        )
        return Response(
            AttendanceSessionSerializer(session).data, status=status.HTTP_201_CREATED
        )


class SessionRosterView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        session = _get_session(pk)
        attendance_service.ensure_owner(session, request.user)
        query = request.query_params.get("q") or request.query_params.get("matricule")
        if query:
            payload = attendance_service.search_students(session, query)
        else:
            payload = attendance_service.roster_status(session)
        return Response(
            {
                "session": AttendanceSessionSerializer(session).data,
                "students": payload,
                "registered": session.records.count(),
            }
        )


class SessionMarkView(APIView):
    """M1 - marquage unitaire par matricule ou identifiant."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        session = _get_session(pk)
        serializer = MarkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = attendance_service.mark(
            session,
            request.user,
            matricule=serializer.validated_data.get("matricule"),
            student_id=serializer.validated_data.get("student_id"),
            status=serializer.validated_data.get("status", AttendanceStatus.PRESENT),
            request=request,
        )
        return Response(
            {
                "record": AttendanceRecordSerializer(record).data,
                "registered": session.records.count(),
            },
            status=status.HTTP_201_CREATED,
        )


class SessionBulkMarkView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        session = _get_session(pk)
        serializer = BulkMarkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = attendance_service.bulk_mark(
            session, request.user, serializer.validated_data["records"], request=request
        )
        result["registered"] = session.records.count()
        return Response(result, status=status.HTTP_201_CREATED)


class SessionCloseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        session = _get_session(pk)
        result = attendance_service.close_session(session, request.user, request=request)
        result["session"] = AttendanceSessionSerializer(session).data
        return Response(result)


class QrStartView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        session = _get_session(pk)
        attendance_service.start_qr(session, request.user, request=request)
        return Response(attendance_service.qr_payload(session))


class QrStateView(APIView):
    """Jeton courant (rotation 10 s) + QR SVG + nombre d'etudiants enregistres."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        session = _get_session(pk)
        attendance_service.ensure_owner(session, request.user)
        return Response(attendance_service.qr_payload(session))


class QrCloseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        session = _get_session(pk)
        attendance_service.close_qr(session, request.user, request=request)
        return Response({"closed": True, "registered": session.records.count()})


class QrScanView(APIView):
    """M2 - scan par l'etudiant authentifie (camera en direct, aucun upload)."""

    permission_classes = [IsStudent]

    def post(self, request):
        if request.FILES:
            return Response(
                {
                    "detail": (
                        "Le scan se fait avec la camera en direct, "
                        "aucun fichier n'est accepte."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = QrScanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = attendance_service.scan_qr(
            request.user, serializer.validated_data["token"], request=request
        )
        return Response(result, status=status.HTTP_201_CREATED)


class MyAbsencesView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        records = (
            AttendanceRecord.objects.filter(
                student=request.user, status=AttendanceStatus.ABSENT
            )
            .select_related(
                "attendance_session__module",
                "attendance_session__program",
                "justification",
            )
            .order_by("-attendance_session__session_date")
        )
        now = timezone.now()
        payload = []
        for record in records:
            justification = getattr(record, "justification", None)
            deadline = (
                justification.deadline_at
                if justification
                else justification_service.deadline_for(record)
            )
            session = record.attendance_session
            payload.append(
                {
                    "record_id": record.pk,
                    "session_id": record.attendance_session_id,
                    "module_id": record.attendance_session.module_id,
                    "module_label": record.attendance_session.module_label,
                    "group_label": record.attendance_session.group_label,
                    "session_date": record.attendance_session.session_date,
                    "absence_state": record.absence_state,
                    "deadline_at": deadline,
                    "can_submit": justification is None and now <= deadline,
                    "justification": (
                        JustificationSerializer(justification).data
                        if justification
                        else None
                    ),
                    "timeline": [
                        {
                            "etape": "ABSENCE_ENREGISTREE",
                            "libelle": "Absence enregistrée",
                            "horodatage": record.marked_at,
                            "acteur": display_name(session.teacher),
                            "fait": True,
                        },
                        {
                            "etape": "JUSTIFICATIF_DEPOSE",
                            "libelle": "Justificatif déposé",
                            "horodatage": justification.submitted_at if justification else None,
                            "acteur": display_name(request.user),
                            "fait": justification is not None,
                        },
                        {
                            "etape": "DECISION_N1",
                            "libelle": "Décision N1",
                            "horodatage": justification.decided_at if justification else None,
                            "acteur": display_name(justification.decided_by)
                            if justification
                            else "",
                            "fait": bool(justification and justification.decided_at),
                            "statut": justification.status if justification else None,
                        },
                    ],
                }
            )
        return Response({"absences": payload, "total": len(payload)})


class JustificationCreateView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk: int):
        justification = justification_service.submit(
            student=request.user,
            record_id=pk,
            reason=request.data.get("reason", ""),
            document=request.FILES.get("document"),
            request=request,
        )
        return Response(
            JustificationSerializer(justification).data, status=status.HTTP_201_CREATED
        )


class JustificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = Justification.objects.select_related(
            "record__attendance_session__module",
            "record__attendance_session__program",
            "student",
        )
        if has_role(request.user, Role.STUDENT):
            queryset = queryset.filter(student=request.user)
        elif is_staff_authority(request.user):
            program_ids = scope_program_ids(request.user)
            if program_ids is not None:
                queryset = queryset.filter(
                    record__attendance_session__program_id__in=program_ids
                )
        elif has_role(request.user, Role.TEACHER):
            queryset = queryset.filter(
                record__attendance_session__teacher=request.user
            )
        else:
            return _forbidden("Acces refuse.")

        params = request.query_params
        module_id = _int_param(params, "module_id")
        program_id = _int_param(params, "group_id", "program_id")
        if params.get("status"):
            queryset = queryset.filter(status=str(params["status"]).upper())
        if module_id is not None:
            queryset = queryset.filter(record__attendance_session__module_id=module_id)
        if program_id is not None:
            queryset = queryset.filter(record__attendance_session__program_id=program_id)
        return Response(JustificationSerializer(queryset[:300], many=True).data)


class JustificationDecisionView(APIView):
    permission_classes = [IsDepartment]

    def post(self, request, pk: int):
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        justification = justification_service.decide(
            reviewer=request.user,
            justification_id=pk,
            action=serializer.validated_data["action"],
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(JustificationSerializer(justification).data)


class JustificationDocumentView(APIView):
    """Telechargement controle du PDF (stockage prive).

    CDC M2 : le justificatif n'est lisible que par l'etudiant concerne et par
    le chef de departement (N1) habilite sur le parcours. L'enseignant est
    notifie de la decision mais n'accede pas au document.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        justification = _get_justification(pk)
        session = justification.record.attendance_session
        allowed = justification.student_id == request.user.pk
        if not allowed:
            allowed = has_scoped_role(request.user, REVIEW_ROLES, session.program)
        if not allowed:
            return _forbidden("Acces refuse.")
        if not justification.document:
            return Response({"detail": "Aucun document."}, status=status.HTTP_404_NOT_FOUND)
        try:
            handle = justification.document.open("rb")
        except FileNotFoundError:
            # Fichier absent du stockage prive : 404 explicite plutot qu'une 500.
            return Response(
                {"detail": "Le document est introuvable sur le serveur."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return FileResponse(
            handle,
            as_attachment=True,
            content_type="application/pdf",
            filename=justification.original_filename or "justificatif.pdf",
        )


class AbsenceCounterListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = AbsenceCounter.objects.select_related("student", "module", "program")
        if has_role(request.user, Role.STUDENT):
            queryset = queryset.filter(student=request.user)
        elif is_staff_authority(request.user):
            program_ids = scope_program_ids(request.user)
            if program_ids is not None:
                queryset = queryset.filter(
                    module__teaching_unit__program_id__in=program_ids
                )
        elif has_role(request.user, Role.TEACHER):
            queryset = queryset.filter(
                module_id__in=scope_module_ids(request.user) or set()
            )
        else:
            return _forbidden("Acces refuse.")

        params = request.query_params
        module_id = _int_param(params, "module_id")
        student_id = _int_param(params, "student_id")
        if module_id is not None:
            queryset = queryset.filter(module_id=module_id)
        if student_id is not None:
            queryset = queryset.filter(student_id=student_id)
        return Response(AbsenceCounterSerializer(queryset[:300], many=True).data)


class ModuleAbsencePolicyView(APIView):
    """RG-11 / RG-12 : reglage N1 du comptage des absences d'un module."""

    permission_classes = [IsAuthenticated]

    def _module(self, request, pk: int):
        module = get_object_or_404(
            Module.objects.select_related(
                "teaching_unit__program__department__faculty"
            ),
            pk=pk,
        )
        program = module.teaching_unit.program
        if has_scoped_role(request.user, STAFF_ROLES, program):
            return module
        if has_role(request.user, Role.TEACHER) and TeachingAssignment.objects.filter(
            teacher=request.user, module=module
        ).exists():
            return module
        raise PermissionDenied("Acces refuse a ce module.")

    def get(self, request, pk: int):
        module = self._module(request, pk)
        policy = policy_service.policy_for(module.pk)
        return Response({"module": module.pk, "module_label": module.name, **policy.as_dict()})

    def put(self, request, pk: int):
        self._module(request, pk)
        serializer = ModuleAbsencePolicySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = policy_service.set_policy(
            request.user,
            pk,
            request=request,
            **serializer.validated_data,
        )
        policy = policy_service.policy_for(row.module_id)
        return Response({"module": row.module_id, **policy.as_dict()})


class AlertListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = AttendanceAlert.objects.select_related("student", "module")
        if has_role(request.user, Role.STUDENT):
            queryset = queryset.filter(student=request.user)
        elif is_staff_authority(request.user):
            program_ids = scope_program_ids(request.user)
            if program_ids is not None:
                queryset = queryset.filter(
                    module__teaching_unit__program_id__in=program_ids
                )
        elif has_role(request.user, Role.TEACHER):
            queryset = queryset.filter(
                module_id__in=scope_module_ids(request.user) or set()
            )
        else:
            return _forbidden("Acces refuse.")

        module_id = _int_param(request.query_params, "module_id")
        if module_id is not None:
            queryset = queryset.filter(module_id=module_id)
        return Response(AttendanceAlertSerializer(queryset[:300], many=True).data)


class AlertDecisionView(APIView):
    """Decision N1 sur une alerte de seuil."""

    permission_classes = [IsDepartment]

    def post(self, request, pk: int):
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        alert = alerts_service.decide_alert(
            reviewer=request.user,
            alert_id=pk,
            action=serializer.validated_data["action"],
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(AttendanceAlertSerializer(alert).data)


class ReportView(APIView):
    """B1 - rapport filtrable, export JSON / CSV / PDF (A2/N1/N2/N3 uniquement)."""

    permission_classes = [IsAuthenticated, IsReportReader]

    def get(self, request):
        params = request.query_params
        report = reports_service.build_report(
            user=request.user,
            student_id=_int_param(params, "student_id"),
            group_id=_int_param(params, "group_id", "program_id"),
            module_id=_int_param(params, "module_id"),
            timetable_session_id=_int_param(params, "timetable_session_id"),
            attendance_session_id=_int_param(params, "attendance_session_id"),
            date_from=_parse_date(params.get("date_from"), "date_from"),
            date_to=_parse_date(params.get("date_to"), "date_to"),
        )
        export = (params.get("export") or "").lower()
        if export == "csv":
            response = HttpResponse(
                reports_service.to_csv(report), content_type="text/csv; charset=utf-8"
            )
            response["Content-Disposition"] = 'attachment; filename="rapport_presences.csv"'
            return response
        if export == "pdf":
            response = HttpResponse(
                reports_service.to_pdf(report), content_type="application/pdf"
            )
            response["Content-Disposition"] = 'attachment; filename="rapport_presences.pdf"'
            return response
        return Response(report)


class ReportDecisionView(APIView):
    """Decision N1 depuis les rapports (justificatif ou alerte de seuil)."""

    permission_classes = [IsDepartment]

    def post(self, request):
        serializer = ReportDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item_type = serializer.validated_data["item_type"]
        item_id = serializer.validated_data["item_id"]
        action = serializer.validated_data["action"]
        reason = serializer.validated_data.get("reason", "")

        if item_type == "justification":
            justification = justification_service.decide(
                reviewer=request.user,
                justification_id=item_id,
                action=action,
                reason=reason,
                request=request,
            )
            return Response(JustificationSerializer(justification).data)

        alert = alerts_service.decide_alert(
            reviewer=request.user,
            alert_id=item_id,
            action=action,
            reason=reason,
            request=request,
        )
        return Response(AttendanceAlertSerializer(alert).data)


class ExclusionPreviewView(APIView):
    """Revue N1 : historique de presence reel avant transmission au doyen."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        student_id = _int_param(request.query_params, "student_id")
        module_id = _int_param(request.query_params, "module_id")
        if not student_id or not module_id:
            return Response(
                {"detail": "Les parametres student_id et module_id sont obligatoires."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            exclusion_service.preview(
                reviewer=request.user, student_id=student_id, module_id=module_id
            )
        )


class ExclusionListCreateView(APIView):
    """B2 - N1 propose, N1/N2/A2 consultent, l'etudiant voit ses dossiers."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = ExclusionCase.objects.select_related(
            "student", "module", "proposed_by", "decided_by"
        )
        if has_role(request.user, Role.STUDENT):
            queryset = queryset.filter(student=request.user)
        elif is_staff_authority(request.user):
            program_ids = scope_program_ids(request.user)
            if program_ids is not None:
                queryset = queryset.filter(
                    module__teaching_unit__program_id__in=program_ids
                )
        elif has_role(request.user, Role.TEACHER):
            queryset = queryset.filter(
                module_id__in=scope_module_ids(request.user) or set()
            )
        else:
            return _forbidden("Acces refuse.")

        if request.query_params.get("status"):
            queryset = queryset.filter(status=str(request.query_params["status"]).upper())
        return Response(ExclusionCaseSerializer(queryset[:200], many=True).data)

    def post(self, request):
        if not has_role(request.user, Role.N1, Role.N3):
            return _forbidden("Seul le departement (N1) peut proposer une exclusion.")
        serializer = ExclusionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        case = exclusion_service.propose(
            reviewer=request.user, request=request, **serializer.validated_data
        )
        return Response(
            ExclusionCaseSerializer(case).data, status=status.HTTP_201_CREATED
        )


class ExclusionDecisionView(APIView):
    permission_classes = [IsFaculty]

    def post(self, request, pk: int):
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        case = exclusion_service.decide(
            reviewer=request.user,
            case_id=pk,
            action=serializer.validated_data["action"],
            reason=serializer.validated_data.get("reason", ""),
            request=request,
        )
        return Response(ExclusionCaseSerializer(case).data)


class ExclusionDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        case = get_object_or_404(
            ExclusionCase.objects.select_related(
                "student", "module", "module__teaching_unit"
            ),
            pk=pk,
        )
        allowed = case.student_id == request.user.pk
        if not allowed and is_staff_authority(request.user):
            program_ids = scope_program_ids(request.user)
            allowed = (
                program_ids is None
                or case.module.teaching_unit.program_id in program_ids
            )
        if not allowed and has_role(request.user, Role.TEACHER):
            allowed = case.module_id in (scope_module_ids(request.user) or set())
        if not allowed:
            return _forbidden("Acces refuse.")
        response = HttpResponse(
            exclusion_service.document_pdf(case), content_type="application/pdf"
        )
        response["Content-Disposition"] = f'attachment; filename="{case.reference}.pdf"'
        return response


class ExclusionVerifyView(APIView):
    """Verification publique d'un document par son jeton QR."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request, token: str):
        case = exclusion_service.get_by_token(token)
        if case is None:
            return Response({"valid": False}, status=status.HTTP_404_NOT_FOUND)
        name = display_name(case.student)
        masked = f"{name[:3]}***" if name else "***"
        return Response(
            {
                "valid": True,
                "reference": case.reference,
                "status": case.status,
                "student": masked,
                "module": case.module_label or case.module_id,
                "decided_at": case.decided_at,
            }
        )


class ProgresStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_role(request.user, Role.N1, Role.N2, Role.N3):
            return _forbidden("Acces refuse.")
        # Un N1/N2 ne voit que les synchronisations des parcours de sa portee.
        queryset = ProgresSync.objects.select_related("record__attendance_session")
        program_ids = scope_program_ids(request.user)
        if program_ids is not None:
            queryset = queryset.filter(
                record__attendance_session__program_id__in=program_ids
            )
        summary = progres_service.status_summary(queryset)
        summary["items"] = ProgresSyncSerializer(queryset[:100], many=True).data
        return Response(summary)


class ProgresSyncView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not has_role(request.user, Role.N1, Role.N2, Role.N3):
            return _forbidden("Acces refuse.")
        limit = request.data.get("limit", 50)
        try:
            limit = max(1, min(200, int(limit)))
        except (TypeError, ValueError):
            limit = 50
        return Response(progres_service.sync_pending(limit=limit))
