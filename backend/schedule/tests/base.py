"""Socle commun des tests M1 : vrais objets P1 (utilisateurs, roles, structure)."""
from __future__ import annotations

from datetime import date, timedelta

from rest_framework.test import APITestCase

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
from authentication.models import User
from authorization.services import assign_role, ensure_default_roles
from schedule.models import Room, ScheduleSession

API = "/api/v1/schedule"


def next_monday(start: date) -> date:
    return start + timedelta(days=(7 - start.weekday()) % 7 or 7)


class ScheduleTestCase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()

    def setUp(self):
        today = date.today()
        self.monday = next_monday(today + timedelta(days=7))
        self.faculty = Faculty.objects.create(code="FST", name="Faculte des Sciences")
        self.department = Department.objects.create(faculty=self.faculty, code="INFO", name="Informatique")
        self.program = Program.objects.create(department=self.department, code="GL", name="Genie Logiciel")
        self.other_department = Department.objects.create(faculty=self.faculty, code="MATH", name="Maths")
        self.other_program = Program.objects.create(department=self.other_department, code="MI", name="Maths")
        self.year = AcademicYear.objects.create(
            label="2025-2026",
            start_date=today - timedelta(days=60),
            end_date=today + timedelta(days=300),
            is_current=True,
        )
        self.semester = Semester.objects.create(
            program=self.program,
            academic_year=self.year,
            number=1,
            start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=150),
        )
        self.semester3 = Semester.objects.create(program=self.program, academic_year=self.year, number=3)
        self.unit = TeachingUnit.objects.create(program=self.program, semester=self.semester, code="UE1", name="UE1")
        self.unit3 = TeachingUnit.objects.create(program=self.program, semester=self.semester3, code="UE3", name="UE3")
        self.module = Module.objects.create(teaching_unit=self.unit, code="ALGO", name="Algorithmique")
        self.module_bd = Module.objects.create(teaching_unit=self.unit, code="BD", name="Bases de donnees")
        self.module_l2 = Module.objects.create(teaching_unit=self.unit3, code="RES", name="Reseaux")
        other_semester = Semester.objects.create(program=self.other_program, academic_year=self.year, number=1)
        other_unit = TeachingUnit.objects.create(
            program=self.other_program, semester=other_semester, code="UEM", name="UEM"
        )
        self.other_module = Module.objects.create(teaching_unit=other_unit, code="ANA", name="Analyse")

        self.teacher = self.user("T001", "A2", "Karim Bensalem")
        self.teacher2 = self.user("T002", "A2", "Sara Haddad")
        self.teacher3 = self.user("T003", "A2", "Rami Zerrouk")
        self.student1 = self.user("MAT001", "A1", "Amina Cherif")
        self.student2 = self.user("MAT002", "A1", "Yacine Belkacem")
        self.student_l2 = self.user("MAT050", "A1", "Lina Deuxieme")
        self.outsider = self.user("MAT900", "A1", "Hors Parcours")
        self.n1 = self.user("N1INFO", "N1", "Dept Info", department=self.department)
        self.n1_math = self.user("N1MATH", "N1", "Dept Maths", department=self.other_department)
        self.n2 = self.user("N2FST", "N2", "Faculte", faculty=self.faculty)
        self.n3 = self.user("N3REC", "N3", "Rectorat")
        self.support = self.user("A3SUP", "A3", "Support")

        for student in (self.student1, self.student2):
            self.enroll(student, level=1)
        self.enroll(self.student_l2, level=2)
        self.enroll(self.outsider, level=1, program=self.other_program)

        for teacher, module in (
            (self.teacher, self.module),
            (self.teacher, self.module_bd),
            (self.teacher, self.module_l2),
            (self.teacher2, self.module),
            (self.teacher2, self.module_bd),
            (self.teacher2, self.other_module),
            (self.teacher3, self.module_l2),
        ):
            TeachingAssignment.objects.create(teacher=teacher, module=module, academic_year=self.year)

        # A101 et B202 sont des amphitheatres : le payload par defaut est un CM,
        # et RG-07 impose un amphi (ou une salle polyvalente) pour un CM.
        self.room = Room.objects.create(code="A101", name="Salle A101", capacity=40, kind="AMPHI", faculty=self.faculty)
        self.room2 = Room.objects.create(code="B202", name="Salle B202", capacity=25, kind="AMPHI", faculty=self.faculty)
        self.amphi = Room.objects.create(code="AMPHI1", name="Amphi 1", capacity=200, kind="AMPHI")

    # ------------------------------------------------------------------ utils
    def user(self, matricule, role=None, name="", **scope) -> User:
        first, _, last = name.partition(" ")
        user = User.objects.create_user(matricule=matricule, password="secret123", first_name=first, last_name=last)
        if role:
            assign_role(user, role, actor=None, **scope)
        return user

    def enroll(self, student, *, level=1, program=None):
        StudentEnrollment.objects.create(
            student=student, program=program or self.program, academic_year=self.year,
            level=level, status=StudentEnrollment.Status.ACTIVE,
        )

    def payload(self, **overrides) -> dict:
        data = {
            "module": self.module.pk,
            "teacher": self.teacher.pk,
            "room": self.room.pk,
            "session_type": "CM",
            "date": self.monday.isoformat(),
            "start_time": "08:00",
            "end_time": "09:30",
        }
        data.update(overrides)
        return data

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def create(self, user=None, expect=201, **overrides):
        response = self.as_user(user or self.n1).post(f"{API}/sessions/", self.payload(**overrides), format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def create_id(self, user=None, **overrides) -> int:
        return self.create(user, **overrides).data["results"][0]["id"]

    def publish_all(self, semester=None):
        """Demande (N1) puis validation (N2) de la publication du semestre."""
        semester = semester or self.semester
        response = self.as_user(self.n1).post(f"{API}/publications/", {"semester": semester.pk}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        approved = self.as_user(self.n2).post(f"{API}/publications/{response.data['id']}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        return approved

    def published_id(self, **overrides) -> int:
        session_id = self.create_id(**overrides)
        self.publish_all(ScheduleSession.objects.get(pk=session_id).semester)
        return session_id
