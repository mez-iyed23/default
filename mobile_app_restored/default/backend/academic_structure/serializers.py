"""Serializers de la structure académique."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework import serializers

from core.serializers import StandardModelSerializer

from .models import (
    AcademicYear,
    DebtEnrollment,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    StudentEnrollment,
    TeachingAssignment,
    TeachingUnit,
)

__all__ = [
    "AcademicYearSerializer",
    "DebtEnrollmentSerializer",
    "DepartmentSerializer",
    "FacultySerializer",
    "ModuleSerializer",
    "ProgramSerializer",
    "SemesterSerializer",
    "StudentEnrollmentSerializer",
    "TeachingAssignmentSerializer",
    "TeachingUnitSerializer",
]

User = get_user_model()


class FacultySerializer(StandardModelSerializer):
    class Meta:
        model = Faculty
        fields = ["id", "code", "name", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class DepartmentSerializer(StandardModelSerializer):
    faculty_code = serializers.CharField(source="faculty.code", read_only=True)

    class Meta:
        model = Department
        fields = [
            "id",
            "faculty",
            "faculty_code",
            "code",
            "name",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "faculty_code", "created_at", "updated_at"]


class ProgramSerializer(StandardModelSerializer):
    department_code = serializers.CharField(source="department.code", read_only=True)
    degree_label = serializers.CharField(source="get_degree_display", read_only=True)

    class Meta:
        model = Program
        fields = [
            "id",
            "department",
            "department_code",
            "code",
            "name",
            "degree",
            "degree_label",
            "duration_years",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "department_code", "degree_label", "created_at", "updated_at"]


class AcademicYearSerializer(StandardModelSerializer):
    class Meta:
        model = AcademicYear
        fields = [
            "id",
            "label",
            "start_date",
            "end_date",
            "is_current",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end <= start:
            raise serializers.ValidationError(
                {"end_date": "La date de fin doit être postérieure à la date de début."}
            )
        return attrs


class SemesterSerializer(StandardModelSerializer):
    program_code = serializers.CharField(source="program.code", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)

    class Meta:
        model = Semester
        fields = [
            "id",
            "program",
            "program_code",
            "academic_year",
            "academic_year_label",
            "number",
            "label",
            "start_date",
            "end_date",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "program_code", "academic_year_label", "created_at", "updated_at"]

    def validate(self, attrs):
        program = attrs.get("program", getattr(self.instance, "program", None))
        number = attrs.get("number", getattr(self.instance, "number", None))
        year = attrs.get("academic_year", getattr(self.instance, "academic_year", None))
        if program and number and program.duration_years:
            max_semester = program.duration_years * 2
            if number > max_semester:
                raise serializers.ValidationError(
                    {
                        "number": (
                            f"Un parcours de {program.duration_years} an(s) compte "
                            f"au plus {max_semester} semestres."
                        )
                    }
                )
        if year and program:
            pass
        return attrs


class TeachingUnitSerializer(StandardModelSerializer):
    program_code = serializers.CharField(source="program.code", read_only=True)
    semester_number = serializers.IntegerField(source="semester.number", read_only=True)

    class Meta:
        model = TeachingUnit
        fields = [
            "id",
            "program",
            "program_code",
            "semester",
            "semester_number",
            "code",
            "name",
            "credits",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "program_code", "semester_number", "created_at", "updated_at"]

    def validate(self, attrs):
        program = attrs.get("program", getattr(self.instance, "program", None))
        semester = attrs.get("semester", getattr(self.instance, "semester", None))
        if program and semester and semester.program_id != program.pk:
            raise serializers.ValidationError(
                {"semester": "Le semestre doit appartenir au même parcours."}
            )
        return attrs


class ModuleSerializer(StandardModelSerializer):
    program_id = serializers.IntegerField(source="teaching_unit.program_id", read_only=True)
    program_code = serializers.CharField(source="teaching_unit.program.code", read_only=True)
    program_name = serializers.CharField(source="teaching_unit.program.name", read_only=True)
    department_name = serializers.CharField(
        source="teaching_unit.program.department.name", read_only=True
    )
    levels = serializers.SerializerMethodField()
    teaching_unit_code = serializers.CharField(source="teaching_unit.code", read_only=True)
    full_code = serializers.CharField(read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = Module
        fields = [
            "id",
            "teaching_unit",
            "teaching_unit_code",
            "program_id",
            "program_code",
            "program_name",
            "department_name",
            "levels",
            "full_code",
            "code",
            "name",
            "credits",
            "coefficient",
            "kind",
            "kind_label",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "program_id",
            "program_code",
            "program_name",
            "department_name",
            "levels",
            "teaching_unit_code",
            "full_code",
            "kind_label",
            "created_at",
            "updated_at",
        ]

    def get_levels(self, module) -> list[int]:
        """Niveaux reellement inscrits au parcours du module (filtre R-02)."""
        return sorted(
            set(
                StudentEnrollment.objects.filter(
                    program_id=module.teaching_unit.program_id
                ).values_list("level", flat=True)
            )
        )


class _UserRefSerializer(serializers.Serializer):
    """Référence minimale d'un utilisateur (lecture seule)."""

    id = serializers.IntegerField(read_only=True)
    matricule = serializers.CharField(read_only=True)
    nom_complet = serializers.CharField(read_only=True)


class StudentEnrollmentSerializer(StandardModelSerializer):
    student = serializers.SerializerMethodField()
    student_id = serializers.PrimaryKeyRelatedField(
        source="student", queryset=User.objects.all(), write_only=True
    )
    program_code = serializers.CharField(source="program.code", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = StudentEnrollment
        fields = [
            "id",
            "student",
            "student_id",
            "program",
            "program_code",
            "academic_year",
            "academic_year_label",
            "level",
            "status",
            "status_label",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "program_code",
            "academic_year_label",
            "status_label",
            "created_at",
            "updated_at",
        ]

    def get_student(self, obj) -> dict:
        return {
            "id": obj.student_id,
            "matricule": obj.student.matricule,
            "nom_complet": obj.student.nom_complet,
        }


class TeachingAssignmentSerializer(StandardModelSerializer):
    teacher = serializers.SerializerMethodField()
    teacher_id = serializers.PrimaryKeyRelatedField(
        source="teacher", queryset=User.objects.all(), write_only=True
    )
    module_full_code = serializers.CharField(source="module.full_code", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)
    responsibility_label = serializers.CharField(
        source="get_responsibility_display", read_only=True
    )

    class Meta:
        model = TeachingAssignment
        fields = [
            "id",
            "teacher",
            "teacher_id",
            "module",
            "module_full_code",
            "academic_year",
            "academic_year_label",
            "responsibility",
            "responsibility_label",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "module_full_code",
            "academic_year_label",
            "responsibility_label",
            "created_at",
            "updated_at",
        ]

    def get_teacher(self, obj) -> dict:
        return {
            "id": obj.teacher_id,
            "matricule": obj.teacher.matricule,
            "nom_complet": obj.teacher.nom_complet,
        }


class DebtEnrollmentSerializer(StandardModelSerializer):
    """CDC M2 / RG-21 : module en dette d'un etudiant, groupe d'origine fige."""

    student = serializers.SerializerMethodField()
    student_id = serializers.PrimaryKeyRelatedField(
        source="student", queryset=User.objects.all(), write_only=True
    )
    module_code = serializers.CharField(source="module.full_code", read_only=True)
    module_name = serializers.CharField(source="module.name", read_only=True)
    program_code = serializers.CharField(source="module.teaching_unit.program.code", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)
    original_program_code = serializers.CharField(source="original_program.code", read_only=True)

    class Meta:
        model = DebtEnrollment
        fields = [
            "id",
            "student",
            "student_id",
            "module",
            "module_code",
            "module_name",
            "program_code",
            "academic_year",
            "academic_year_label",
            "original_program",
            "original_program_code",
            "original_level",
            "original_group_label",
            "group_label",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "module_code",
            "module_name",
            "program_code",
            "academic_year_label",
            "original_program",
            "original_program_code",
            "original_level",
            "created_at",
            "updated_at",
        ]

    def get_student(self, obj) -> dict:
        return {
            "id": obj.student_id,
            "matricule": obj.student.matricule,
            "nom_complet": obj.student.nom_complet,
        }
