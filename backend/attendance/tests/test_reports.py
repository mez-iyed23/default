from datetime import date, timedelta

from academic_structure.models import Module, Program, Semester, TeachingAssignment, TeachingUnit

from attendance.constants import AttendanceStatus
from attendance.tests.base import API, BaseAttendanceTest
from authentication.models import User


class ReportTests(BaseAttendanceTest):
    def setUp(self):
        super().setUp()
        # Groupe GL L1 / module Algorithmique : 2 presents, 1 absent.
        first = self.open_session()
        self.mark(first, "MAT001", AttendanceStatus.PRESENT)
        self.mark(first, "MAT002", AttendanceStatus.PRESENT)
        self.mark(first, "MAT003", AttendanceStatus.ABSENT)
        self.close_session(first)

        # Second module du meme groupe : une absence pour l'etudiant 1.
        self.module2 = self.make_module("BD", "Bases de donnees")
        TeachingAssignment.objects.create(
            teacher=self.teacher, module=self.module2, academic_year=self.year
        )
        second = self.open_session(module=self.module2.pk, student_ids=[self.student1.pk])
        self.close_session(second)

        # Groupe different (parcours IA) : un etudiant present.
        self.program2 = Program.objects.create(
            department=self.department, code="IA", name="Intelligence Artificielle"
        )
        semester2 = Semester.objects.create(
            program=self.program2, academic_year=self.year, number=1
        )
        unit2 = TeachingUnit.objects.create(
            program=self.program2, semester=semester2, code="UE1", name="UE IA"
        )
        self.module3 = Module.objects.create(
            teaching_unit=unit2, code="ML", name="Machine Learning"
        )
        TeachingAssignment.objects.create(
            teacher=self.teacher, module=self.module3, academic_year=self.year
        )
        self.student4 = self.make_user("MAT004", "A1", "Sami Trabelsi")
        self.enroll(self.student4, program=self.program2)
        third = self.open_session(module=self.module3.pk, program=self.program2.pk)
        self.mark(third, "MAT004", AttendanceStatus.PRESENT)
        self.close_session(third)

    def report(self, user=None, **params):
        self.client.force_authenticate(user or self.n1)
        return self.client.get(f"{API}/reports/", params)

    def test_report_totals_and_student_rows(self):
        response = self.report()
        self.assertEqual(response.status_code, 200, response.data)
        rows = {row["matricule"]: row for row in response.data["students"]}

        self.assertEqual(rows["MAT001"]["total_sessions"], 2)
        self.assertEqual(rows["MAT001"]["present"], 1)
        self.assertEqual(rows["MAT001"]["absent"], 1)
        self.assertEqual(rows["MAT001"]["attendance_rate"], 50.0)

        self.assertEqual(rows["MAT002"]["present"], 1)
        self.assertEqual(rows["MAT003"]["unjustified"], 1)
        self.assertEqual(rows["MAT004"]["present"], 1)

        totals = response.data["totals"]
        self.assertEqual(totals["students"], 4)
        self.assertEqual(totals["present"], 3)
        self.assertEqual(totals["absent"], 2)
        self.assertEqual(totals["attendance_rate"], 60.0)

    def test_filter_by_module(self):
        response = self.report(module_id=self.module2.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["students"]), 1)
        self.assertEqual(response.data["students"][0]["matricule"], "MAT001")
        self.assertEqual(response.data["students"][0]["total_sessions"], 1)

    def test_filter_by_group_and_student(self):
        by_group = self.report(group_id=self.program2.pk)
        self.assertEqual(by_group.data["totals"]["students"], 1)
        self.assertEqual(by_group.data["students"][0]["matricule"], "MAT004")

        by_student = self.report(student_id=self.student2.pk)
        self.assertEqual(len(by_student.data["students"]), 1)
        self.assertEqual(by_student.data["students"][0]["matricule"], "MAT002")

    def test_filter_by_period(self):
        today = date.today()
        inside = self.report(
            date_from=(today - timedelta(days=1)).isoformat(), date_to=today.isoformat()
        )
        self.assertEqual(inside.data["totals"]["students"], 4)

        empty = self.report(
            date_from=(today + timedelta(days=1)).isoformat(),
            date_to=(today + timedelta(days=2)).isoformat(),
        )
        self.assertEqual(empty.data["totals"]["students"], 0)

    def test_student_only_sees_own_attendance(self):
        response = self.report(user=self.student1)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["students"]), 1)
        self.assertEqual(response.data["students"][0]["matricule"], "MAT001")

    def test_teacher_only_sees_own_sessions(self):
        response = self.report(user=self.other_teacher)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["students"], [])

    def test_csv_export(self):
        response = self.report(export="csv")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/csv"))
        self.assertIn("attachment", response["Content-Disposition"])

        text = response.content.decode("utf-8-sig")
        self.assertIn("Matricule;Etudiant;Seances", text)
        self.assertIn("MAT001", text)
        self.assertIn("TOTAL", text)
        self.assertEqual(len(text.strip().splitlines()), 6)

    def test_pdf_export(self):
        response = self.report(export="pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn(b"%%EOF", response.content)
        self.assertIn(b"Rapport de presence", response.content)

    def test_report_includes_alerts_and_decisions(self):
        self.absences_for(self.student3, 2)
        response = self.report(student_id=self.student3.pk)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["alerts"])
        levels = {alert["level"] for alert in response.data["alerts"]}
        self.assertIn("UNJUSTIFIED_WARNING", levels)

    def test_unknown_role_is_denied(self):
        nobody = User.objects.create_user(matricule="NOROLE", password="x")
        self.client.force_authenticate(nobody)
        response = self.client.get(f"{API}/reports/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["students"], [])
