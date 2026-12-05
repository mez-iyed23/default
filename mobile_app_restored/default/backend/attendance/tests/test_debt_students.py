"""CDC M2 / RG-21 : etudiants en dette — roster, API et groupe d'origine."""
from __future__ import annotations

from academic_structure.models import DebtEnrollment, Program, Semester, StudentEnrollment
from attendance.constants import AttendanceStatus
from attendance.tests.base import API, BaseAttendanceTest

DEBT = "/api/v1/debt-enrollments"


class DebtEnrollmentTests(BaseAttendanceTest):
    def setUp(self):
        super().setUp()
        self.other_program = Program.objects.create(
            department=self.department, code="MI", name="Mathematiques"
        )
        Semester.objects.create(program=self.other_program, academic_year=self.year, number=1)
        self.debtor = self.make_user("MATDEBT", "A1", "Samir Redoublant")
        self.enroll(self.debtor, program=self.other_program)

    def test_debt_student_appears_in_module_roster_and_can_be_marked(self):
        DebtEnrollment.objects.create(
            student=self.debtor,
            module=self.module,
            academic_year=self.year,
            original_program=self.other_program,
            original_level=1,
        )
        session_id = self.open_session()
        self.client.force_authenticate(self.teacher)
        roster = self.client.get(f"{API}/sessions/{session_id}/roster/")
        self.assertEqual(roster.status_code, 200)
        self.assertIn("MATDEBT", {student["matricule"] for student in roster.data["students"]})
        self.assertEqual(len(roster.data["students"]), 4)
        marked = self.mark(session_id, "MATDEBT", AttendanceStatus.PRESENT)
        self.assertEqual(marked.status_code, 201, marked.data)

    def test_debt_student_without_regular_cohort_is_still_enrolled(self):
        # Etudiant d'un autre parcours, aucune inscription dans GL L1.
        self.open_session()
        self.assertFalse(
            StudentEnrollment.objects.filter(student=self.debtor, program=self.program).exists()
        )
        DebtEnrollment.objects.create(
            student=self.debtor,
            module=self.module,
            academic_year=self.year,
            original_program=self.other_program,
            original_level=1,
        )
        session_id = self.open_session(slot="DEBT2")
        self.client.force_authenticate(self.teacher)
        roster = self.client.get(f"{API}/sessions/{session_id}/roster/")
        self.assertIn("MATDEBT", {student["matricule"] for student in roster.data["students"]})

    def test_api_keeps_original_group_and_rejects_duplicates(self):
        self.client.force_authenticate(self.n1)
        created = self.client.post(
            f"{DEBT}/",
            {
                "student_id": self.debtor.pk,
                "module": self.module.pk,
                "academic_year": self.year.pk,
                "notes": "RG-21",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["original_program"], self.other_program.pk)
        self.assertEqual(created.data["original_level"], 1)

        duplicate = self.client.post(
            f"{DEBT}/",
            {
                "student_id": self.debtor.pk,
                "module": self.module.pk,
                "academic_year": self.year.pk,
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

    def test_api_rejects_student_without_enrollment(self):
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"{DEBT}/",
            {
                "student_id": self.outsider.pk,
                "module": self.module.pk,
                "academic_year": self.year.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_teacher_cannot_manage_debt_enrollments(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            f"{DEBT}/",
            {
                "student_id": self.debtor.pk,
                "module": self.module.pk,
                "academic_year": self.year.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)
