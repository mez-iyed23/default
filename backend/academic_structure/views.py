"""API de la structure académique.

Chaque vue déclare les rôles autorisés en lecture et en écriture :

* N1 (département) gère la structure de son périmètre ;
* N2 (faculté) et N3 (rectorat) ont autorité sur la structure ;
* les autres rôles consultent.
"""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from audit.constants import AuditAction
from audit.mixins import AuditedModelViewSetMixin
from audit.services import log_event
from authorization.permissions import IsActiveAuthenticated, RoleBasedAccess
from authorization.services import has_any_role

from .models import (
    AcademicYear,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    StudentEnrollment,
    TeachingAssignment,
    TeachingUnit,
)
from .serializers import (
    AcademicYearSerializer,
    DepartmentSerializer,
    FacultySerializer,
    ModuleSerializer,
    ProgramSerializer,
    SemesterSerializer,
    StudentEnrollmentSerializer,
    TeachingAssignmentSerializer,
    TeachingUnitSerializer,
)
from .services import assign_teacher, enroll_student, modules_for_teacher

__all__ = [
    "AcademicYearViewSet",
    "DepartmentViewSet",
    "FacultyViewSet",
    "ModuleViewSet",
    "ProgramViewSet",
    "SemesterViewSet",
    "StudentEnrollmentViewSet",
    "TeachingAssignmentViewSet",
    "TeachingUnitViewSet",
]

STRUCTURE_WRITE_ROLES = ("N1", "N2", "N3")
FACULTY_WRITE_ROLES = ("N2", "N3")
STUDENT_ROLE = "A1"


class FacultyViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Facultés et instituts."""

    queryset = Faculty.objects.all()
    serializer_class = FacultySerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = FACULTY_WRITE_ROLES
    search_fields = ["code", "name"]
    ordering_fields = ["code", "name"]
    audit_fields = ["code", "name", "is_active"]


class DepartmentViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Départements."""

    queryset = Department.objects.select_related("faculty").all()
    serializer_class = DepartmentSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = STRUCTURE_WRITE_ROLES
    search_fields = ["code", "name", "faculty__code"]
    ordering_fields = ["code", "name"]
    audit_fields = ["faculty", "code", "name", "is_active"]

    def get_queryset(self):
        queryset = super().get_queryset()
        faculty = self.request.query_params.get("faculty")
        if faculty:
            queryset = queryset.filter(faculty_id=faculty)
        return queryset


class ProgramViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Parcours (filières)."""

    queryset = Program.objects.select_related("department__faculty").all()
    serializer_class = ProgramSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = STRUCTURE_WRITE_ROLES
    search_fields = ["code", "name", "department__code"]
    ordering_fields = ["code", "name", "degree"]
    audit_fields = ["department", "code", "name", "degree", "duration_years", "is_active"]

    def get_queryset(self):
        queryset = super().get_queryset()
        department = self.request.query_params.get("department")
        if department:
            queryset = queryset.filter(department_id=department)
        return queryset


class AcademicYearViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Années académiques (écriture réservée au rectorat)."""

    queryset = AcademicYear.objects.all()
    serializer_class = AcademicYearSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = ("N3",)
    search_fields = ["label"]
    ordering_fields = ["start_date", "label"]
    audit_fields = ["label", "start_date", "end_date", "is_current"]


class SemesterViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Semestres d'un parcours."""

    queryset = Semester.objects.select_related("program", "academic_year").all()
    serializer_class = SemesterSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = STRUCTURE_WRITE_ROLES
    search_fields = ["label", "program__code"]
    ordering_fields = ["number", "start_date"]
    audit_fields = ["program", "academic_year", "number", "label"]

    def get_queryset(self):
        queryset = super().get_queryset()
        for param, field in (
            ("program", "program_id"),
            ("academic_year", "academic_year_id"),
        ):
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        return queryset


class TeachingUnitViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Unités d'enseignement."""

    queryset = TeachingUnit.objects.select_related("program", "semester").all()
    serializer_class = TeachingUnitSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = STRUCTURE_WRITE_ROLES
    search_fields = ["code", "name", "program__code"]
    ordering_fields = ["code", "name"]
    audit_fields = ["program", "semester", "code", "name", "credits"]

    def get_queryset(self):
        queryset = super().get_queryset()
        program = self.request.query_params.get("program")
        if program:
            queryset = queryset.filter(program_id=program)
        semester = self.request.query_params.get("semester")
        if semester:
            queryset = queryset.filter(semester_id=semester)
        return queryset


class ModuleViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Modules.

    Deux modules peuvent porter le même nom : l'identité publique est
    ``full_code`` (``parcours-UE-module``), jamais le libellé.
    """

    queryset = Module.objects.select_related("teaching_unit__program").all()
    serializer_class = ModuleSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = STRUCTURE_WRITE_ROLES
    search_fields = ["code", "name", "teaching_unit__code", "teaching_unit__program__code"]
    ordering_fields = ["code", "name", "credits"]
    audit_fields = ["teaching_unit", "code", "name", "credits", "coefficient", "kind", "is_active"]

    def get_queryset(self):
        queryset = super().get_queryset()
        for param, field in (
            ("teaching_unit", "teaching_unit_id"),
            ("program", "teaching_unit__program_id"),
        ):
            value = self.request.query_params.get(param)
            if value:
                queryset = queryset.filter(**{field: value})
        name = self.request.query_params.get("name")
        if name:
            queryset = queryset.filter(name__icontains=name)
        return queryset


class StudentEnrollmentViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Inscriptions des étudiants.

    Un étudiant (A1) ne voit que ses propres inscriptions ; l'administration
    (A3, N1, N2, N3) et les enseignants (A2) voient tout.
    """

    queryset = StudentEnrollment.objects.select_related(
        "student", "program", "academic_year"
    ).all()
    serializer_class = StudentEnrollmentSerializer
    permission_classes = [IsActiveAuthenticated]
    search_fields = ["student__matricule", "student__last_name", "program__code"]
    ordering_fields = ["created_at", "level"]
    audit_fields = ["student", "program", "academic_year", "level", "status"]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not (
            user.is_superuser or has_any_role(user, ("A2", "A3", "N1", "N2", "N3"))
        ):
            queryset = queryset.filter(student=user)
        program = self.request.query_params.get("program")
        if program:
            queryset = queryset.filter(program_id=program)
        academic_year = self.request.query_params.get("academic_year")
        if academic_year:
            queryset = queryset.filter(academic_year_id=academic_year)
        return queryset

    def get_permissions(self):
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return [RoleBasedAccess()]
        return [IsActiveAuthenticated()]

    def perform_create(self, serializer):
        data = serializer.validated_data
        enrollment, _ = enroll_student(
            data["student"],
            data["program"],
            data["academic_year"],
            level=data.get("level", 1),
            status=data.get("status", StudentEnrollment.Status.ACTIVE),
            actor=self.request.user,
            request=self.request,
        )
        serializer.instance = enrollment


class TeachingAssignmentViewSet(AuditedModelViewSetMixin, viewsets.ModelViewSet):
    """Affectations d'enseignement."""

    queryset = TeachingAssignment.objects.select_related(
        "teacher", "module__teaching_unit__program", "academic_year"
    ).all()
    serializer_class = TeachingAssignmentSerializer
    permission_classes = [RoleBasedAccess]
    read_roles: tuple = ()
    write_roles = STRUCTURE_WRITE_ROLES
    search_fields = ["teacher__matricule", "module__code", "module__name"]
    ordering_fields = ["created_at"]
    audit_fields = ["teacher", "module", "academic_year", "responsibility"]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not (
            user.is_superuser or has_any_role(user, ("A3", "N1", "N2", "N3"))
        ):
            # Un enseignant ne voit que ses propres affectations.
            queryset = queryset.filter(teacher=user)
        module = self.request.query_params.get("module")
        if module:
            queryset = queryset.filter(module_id=module)
        academic_year = self.request.query_params.get("academic_year")
        if academic_year:
            queryset = queryset.filter(academic_year_id=academic_year)
        return queryset

    def perform_create(self, serializer):
        data = serializer.validated_data
        assignment, _ = assign_teacher(
            data["teacher"],
            data["module"],
            data["academic_year"],
            responsibility=data.get(
                "responsibility", TeachingAssignment.Responsibility.ENSEIGNANT
            ),
            actor=self.request.user,
            request=self.request,
        )
        serializer.instance = assignment

    @extend_schema(
        tags=["Structure académique"],
        summary="Mes modules (enseignant)",
        responses={200: ModuleSerializer(many=True)},
    )
    @action(detail=False, methods=["get"], url_path="my-modules")
    def my_modules(self, request):
        modules = modules_for_teacher(request.user)
        log_event(
            action=AuditAction.ACADEMIC_UPDATED,
            actor=request.user,
            metadata={"operation": "list_own_modules"},
            request=request,
        )
        return Response(ModuleSerializer(modules, many=True).data, status=status.HTTP_200_OK)
