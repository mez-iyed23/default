"""Tests de la structure académique."""

from __future__ import annotations

from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from academic_structure.models import (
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
from academic_structure.services import assign_teacher, enroll_student
from core.testing import P1APITestCase


class AcademicHierarchyTests(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(code="FST", name="Faculté des Sciences")
        self.department = Department.objects.create(
            faculty=self.faculty, code="INFO", name="Informatique"
        )
        self.program = Program.objects.create(
            department=self.department, code="GL", name="Génie Logiciel", duration_years=3
        )
        self.year = AcademicYear.objects.create(
            label="2025-2026",
            start_date=date(2025, 9, 15),
            end_date=date(2026, 7, 15),
            is_current=True,
        )
        self.semester = Semester.objects.create(
            program=self.program, academic_year=self.year, number=1
        )
        self.unit = TeachingUnit.objects.create(
            program=self.program, semester=self.semester, code="UE1", name="UE 1"
        )

    # -- Contraintes --------------------------------------------------------
    def test_department_code_unique_per_faculty(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Department.objects.create(
                    faculty=self.faculty, code="INFO", name="Doublon"
                )

    def test_same_department_code_allowed_in_another_faculty(self):
        other = Faculty.objects.create(code="FSEG", name="Économie")
        Department.objects.create(faculty=other, code="INFO", name="Informatique")
        self.assertEqual(Department.objects.filter(code="INFO").count(), 2)

    def test_only_one_current_academic_year(self):
        second = AcademicYear.objects.create(
            label="2026-2027", start_date=date(2026, 9, 15), end_date=date(2027, 7, 15)
        )
        # Créer une année non courante ne retire pas le drapeau à l'année en cours.
        self.assertTrue(AcademicYear.objects.get(pk=self.year.pk).is_current)

        second.is_current = True
        second.save()
        self.year.refresh_from_db()
        self.assertFalse(self.year.is_current)
        self.assertEqual(AcademicYear.objects.filter(is_current=True).count(), 1)

    def test_academic_year_end_must_follow_start(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AcademicYear.objects.create(
                    label="INVALIDE",
                    start_date=date(2026, 7, 15),
                    end_date=date(2026, 1, 1),
                )

    # -- Modules homonymes --------------------------------------------------
    def test_same_module_name_allowed_in_two_programs(self):
        other_program = Program.objects.create(
            department=self.department, code="SI", name="Systèmes d'information"
        )
        other_semester = Semester.objects.create(
            program=other_program, academic_year=self.year, number=1
        )
        other_unit = TeachingUnit.objects.create(
            program=other_program, semester=other_semester, code="UE1", name="UE 1"
        )
        first = Module.objects.create(
            teaching_unit=self.unit, code="ALGO", name="Algorithmique"
        )
        second = Module.objects.create(
            teaching_unit=other_unit, code="ALGO", name="Algorithmique"
        )
        self.assertEqual(first.name, second.name)
        # L'identité publique reste distincte : parcours-UE-module.
        self.assertNotEqual(first.full_code, second.full_code)
        self.assertEqual(first.full_code, "GL-UE1-ALGO")
        self.assertEqual(second.full_code, "SI-UE1-ALGO")

    def test_module_code_unique_within_teaching_unit(self):
        Module.objects.create(teaching_unit=self.unit, code="ALGO", name="Algorithmique")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Module.objects.create(
                    teaching_unit=self.unit, code="ALGO", name="Autre libellé"
                )

    # -- Services -----------------------------------------------------------
    def test_enrollment_is_idempotent_and_grants_student_role(self):
        from django.contrib.auth import get_user_model

        student = get_user_model().objects.create_user(
            matricule="ETU500", password="MotDePasse!2026", first_name="A", last_name="B"
        )
        first, created = enroll_student(student, self.program, self.year, level=1)
        second, created_again = enroll_student(student, self.program, self.year, level=1)
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(StudentEnrollment.objects.filter(student=student).count(), 1)
        self.assertIn("A1", student.role_codes)

    def test_enrollment_level_is_validated(self):
        from core.exceptions import ValidationError

        student = self._student("ETU501")
        with self.assertRaises(ValidationError):
            enroll_student(student, self.program, self.year, level=9)

    def test_teaching_assignment_is_idempotent_and_grants_teacher_role(self):
        teacher = self._student("ENS500")
        module = Module.objects.create(
            teaching_unit=self.unit, code="PROG", name="Programmation"
        )
        first, created = assign_teacher(teacher, module, self.year)
        second, created_again = assign_teacher(teacher, module, self.year)
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            TeachingAssignment.objects.filter(teacher=teacher, module=module).count(), 1
        )
        self.assertIn("A2", teacher.role_codes)

    @staticmethod
    def _student(matricule):
        from django.contrib.auth import get_user_model

        return get_user_model().objects.create_user(
            matricule=matricule,
            password="MotDePasse!2026",
            first_name="Test",
            last_name=matricule,
        )


class AcademicAPITests(P1APITestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(code="FST", name="Faculté")
        self.department = Department.objects.create(
            faculty=self.faculty, code="INFO", name="Informatique"
        )
        self.program = Program.objects.create(
            department=self.department, code="GL", name="Génie Logiciel"
        )
        self.year = AcademicYear.objects.create(
            label="2025-2026",
            start_date=date(2025, 9, 15),
            end_date=date(2026, 7, 15),
            is_current=True,
        )
        self.semester = Semester.objects.create(
            program=self.program, academic_year=self.year, number=1
        )
        self.unit = TeachingUnit.objects.create(
            program=self.program, semester=self.semester, code="UE1", name="UE 1"
        )
        self.manager = self.make_user("DEP001", roles=("N1",))
        self.student = self.make_user("ETU600", roles=("A1",))

    def test_n1_can_create_module(self):
        self.authenticate(self.manager)
        response = self.client.post(
            "/api/v1/modules/",
            {
                "teaching_unit": self.unit.pk,
                "code": "ALGO",
                "name": "Algorithmique",
                "credits": 3,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["full_code"], "GL-UE1-ALGO")

    def test_student_cannot_create_module(self):
        self.authenticate(self.student)
        response = self.client.post(
            "/api/v1/modules/",
            {"teaching_unit": self.unit.pk, "code": "X", "name": "X"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_only_n3_manages_academic_years(self):
        self.authenticate(self.manager)
        response = self.client.post(
            "/api/v1/academic-years/",
            {"label": "2027-2028", "start_date": "2027-09-15", "end_date": "2028-07-15"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_student_only_sees_own_enrollments(self):
        other = self.make_user("ETU601", roles=("A1",))
        enroll_student(self.student, self.program, self.year)
        enroll_student(other, self.program, self.year)
        self.authenticate(self.student)
        response = self.client.get("/api/v1/enrollments/")
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["student"]["id"], self.student.pk)
