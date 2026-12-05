"""Socle commun des tests du module presences (contrats P1 reels).

Chaque test manipule de vrais objets du socle : ``authentication.User`` avec
matricule, roles ``authorization`` (A1, A2, N1, N2), structure academique
(faculte, departement, parcours, annee, module) et inscriptions.
"""
from __future__ import annotations

from datetime import date, timedelta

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
from attendance.constants import AttendanceStatus
from attendance.models import AttendanceRecord, AttendanceSession
from authentication.models import User
from authorization.services import assign_role, ensure_default_roles
from rest_framework.test import APITestCase

API = "/api/v1/attendance"


class BaseAttendanceTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        ensure_default_roles()

    # ------------------------------------------------------------------ setup
    def setUp(self):
        self._sequence = 0
        self.faculty = Faculty.objects.create(code="FST", name="Faculte des Sciences")
        self.department = Department.objects.create(
            faculty=self.faculty, code="INFO", name="Informatique"
        )
        self.program = Program.objects.create(
            department=self.department, code="GL", name="Genie Logiciel"
        )
        self.year = AcademicYear.objects.create(
            label="2025-2026",
            start_date=date(2025, 9, 1),
            end_date=date(2026, 6, 30),
            is_current=True,
        )
        self.semester = Semester.objects.create(
            program=self.program, academic_year=self.year, number=1
        )
        self.unit = TeachingUnit.objects.create(
            program=self.program, semester=self.semester, code="UE1", name="UE Fondamentale"
        )
        self.module = Module.objects.create(
            teaching_unit=self.unit, code="ALGO", name="Algorithmique"
        )

        self.module_label = self.module.name
        self.group_label = "GL L1"

        self.teacher = self.make_user("T001", "A2", "Karim Bensalem")
        self.other_teacher = self.make_user("T002", "A2", "Sara Haddad")
        self.student1 = self.make_user("MAT001", "A1", "Amina Cherif")
        self.student2 = self.make_user("MAT002", "A1", "Yacine Belkacem")
        self.student3 = self.make_user("MAT003", "A1", "Nour Bouzid")
        self.outsider = self.make_user("MAT900", "A1", "Hors Groupe")
        self.n1 = self.make_user("N1INFO", "N1", "Dept Informatique", department=self.department)
        self.n2 = self.make_user("N2FST", "N2", "Faculte", faculty=self.faculty)

        self.enroll(self.student1, self.student2, self.student3)
        TeachingAssignment.objects.create(
            teacher=self.teacher, module=self.module, academic_year=self.year
        )

    # ------------------------------------------------------------------ utils
    def make_user(self, matricule: str, role: str | None = None, name: str = "", **scope) -> User:
        first, _, last = name.partition(" ")
        user = User.objects.create_user(
            matricule=matricule,
            password="secret123",
            first_name=first,
            last_name=last,
        )
        if role:
            assign_role(user, role, actor=None, **scope)
        return user

    def enroll(self, *students, level: int = 1, program=None, year=None):
        for student in students:
            StudentEnrollment.objects.create(
                student=student,
                program=program or self.program,
                academic_year=year or self.year,
                level=level,
                status=StudentEnrollment.Status.ACTIVE,
            )

    def make_module(self, code: str, name: str) -> Module:
        return Module.objects.create(teaching_unit=self.unit, code=code, name=name)

    def next_slot(self) -> str:
        self._sequence += 1
        return f"CR{self._sequence:03d}"

    def session_payload(self, **overrides) -> dict:
        payload = {
            "module": self.module.pk,
            "program": self.program.pk,
            "academic_year": self.year.pk,
            "level": 1,
            "slot": self.next_slot(),
            "session_date": date.today().isoformat(),
        }
        payload.update(overrides)
        return payload

    def open_session(self, user=None, *, expect: int = 201, **overrides):
        self.client.force_authenticate(user or self.teacher)
        response = self.client.post(
            f"{API}/sessions/", self.session_payload(**overrides), format="json"
        )
        assert response.status_code == expect, response.data
        return response.data["id"] if expect == 201 else response

    def mark(self, session_id: int, matricule: str, status: str = AttendanceStatus.PRESENT, user=None):
        self.client.force_authenticate(user or self.teacher)
        return self.client.post(
            f"{API}/sessions/{session_id}/records/",
            {"matricule": matricule, "status": status},
            format="json",
        )

    def close_session(self, session_id: int, user=None):
        self.client.force_authenticate(user or self.teacher)
        return self.client.post(f"{API}/sessions/{session_id}/close/", {}, format="json")

    def absences_for(self, student, count: int, *, module=None, session_date=None, **overrides):
        """Cree `count` seances ou seul `student` figure, puis les cloture."""
        session_ids = []
        for _ in range(count):
            session_id = self.open_session(
                module=(module or self.module).pk,
                session_date=(session_date or date.today()).isoformat(),
                student_ids=[student.pk],
                **overrides,
            )
            self.close_session(session_id)
            session_ids.append(session_id)
        return session_ids

    def records_of(self, student, module=None):
        return list(
            AttendanceRecord.objects.filter(
                student=student,
                attendance_session__module=module or self.module,
            ).order_by("attendance_session__session_date", "pk")
        )

    def submit_justification(
        self, record_id: int, user=None, content: bytes | None = None, name="justif.pdf"
    ):
        from django.core.files.uploadedfile import SimpleUploadedFile

        payload = (
            content
            if content is not None
            else b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n%%EOF\n"
        )
        upload = SimpleUploadedFile(name, payload, content_type="application/pdf")
        self.client.force_authenticate(user or self.student1)
        return self.client.post(
            f"{API}/absences/{record_id}/justification/",
            {"reason": "Maladie justifiee par un certificat medical.", "document": upload},
            format="multipart",
        )

    def counters(self, module=None):
        self.client.force_authenticate(self.n1)
        response = self.client.get(
            f"{API}/counters/", {"module_id": (module or self.module).pk}
        )
        assert response.status_code == 200, response.data
        return response.data

    def session_model(self, session_id: int) -> AttendanceSession:
        return AttendanceSession.objects.get(pk=session_id)

    def now_offset(self, seconds: int):
        from django.utils import timezone

        return timezone.now() + timedelta(seconds=seconds)
