"""Portee des lectures P3 : aucun role ne lit hors de son perimetre P1.

Regressions des vulnerabilites S-1 / S-2 de la revue de code :

  * un N1 d'un departement ne lit ni les seances, compteurs, alertes,
    justificatifs (metadonnees et PDF), exclusions ni rapports d'un autre
    departement ;
  * un N2 d'une faculte ne lit pas les donnees d'une autre faculte ;
  * un A2 ne lit les compteurs et alertes que des modules auxquels il est
    affecte (``TeachingAssignment``) ;
  * N3 et superutilisateur conservent l'acces global du socle P1 ;
  * l'etudiant ne voit que ses propres donnees ;
  * les operations autorisees continuent de fonctionner.
"""
from __future__ import annotations

from academic_structure.models import (
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    TeachingAssignment,
    TeachingUnit,
)
from attendance.tests.base import API, BaseAttendanceTest


class ReadScopeTests(BaseAttendanceTest):
    """Chaque test compare le perimetre A (base) au perimetre B (autre)."""

    def setUp(self):
        super().setUp()
        # --- Perimetre B : autre faculte, autre departement, autre parcours.
        self.other_faculty = Faculty.objects.create(code="FSE", name="Autre faculte")
        self.other_department = Department.objects.create(
            faculty=self.other_faculty, code="MATH", name="Mathematiques"
        )
        self.other_program = Program.objects.create(
            department=self.other_department, code="MA", name="Mathematiques appliquees"
        )
        self.other_semester = Semester.objects.create(
            program=self.other_program, academic_year=self.year, number=1
        )
        self.other_unit = TeachingUnit.objects.create(
            program=self.other_program,
            semester=self.other_semester,
            code="UE2",
            name="UE Mathematiques",
        )
        self.other_module = Module.objects.create(
            teaching_unit=self.other_unit, code="ANALYSE", name="Analyse"
        )
        self.other_teacher = self.make_user("T900", "A2", "Autre Enseignant")
        self.other_student = self.make_user("MATB01", "A1", "Etudiant B")
        self.enroll(self.other_student, program=self.other_program)
        TeachingAssignment.objects.create(
            teacher=self.other_teacher, module=self.other_module, academic_year=self.year
        )
        self.other_n1 = self.make_user(
            "N1MATH", "N1", "Dept Maths", department=self.other_department
        )
        self.other_n2 = self.make_user("N2FSE", "N2", "Fac FSE", faculty=self.other_faculty)
        self.n3 = self.make_user("N3REC", "N3", "Rectorat")

        # Six absences dans le perimetre B : compteur + alertes de seuil (RG-12).
        self.other_session_ids = []
        for index in range(6):
            session_id = self.open_session(
                user=self.other_teacher,
                module=self.other_module.pk,
                program=self.other_program.pk,
                slot=f"B{index + 1}",
            )
            self.close_session(session_id, user=self.other_teacher)
            self.other_session_ids.append(session_id)
        self.other_session_id = self.other_session_ids[0]
        self.other_record = self.records_of(self.other_student, module=self.other_module)[0]
        justification = self.submit_justification(
            self.other_record.pk, user=self.other_student
        )
        assert justification.status_code == 201, justification.data
        self.other_justification_id = justification.data["id"]

        self.client.force_authenticate(self.other_n1)
        case = self.client.post(
            f"{API}/exclusions/",
            {
                "student_id": self.other_student.pk,
                "module_id": self.other_module.pk,
                "reason": "Absences repetees non justifiees sur ce module.",
            },
            format="json",
        )
        assert case.status_code == 201, case.data
        self.other_case_id = case.data["id"]

        # --- Perimetre A : six absences du groupe de base (module ALGO / GL).
        self.absences_for(self.student1, 6)
        record_a = self.records_of(self.student1)[0]
        justification_a = self.submit_justification(record_a.pk, user=self.student1)
        assert justification_a.status_code == 201, justification_a.data
        self.justification_a_id = justification_a.data["id"]

    # -- N1 : perimetre departement ---------------------------------------
    def test_n1_cannot_list_other_department_justifications(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/justifications/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {item["id"] for item in response.data}
        self.assertNotIn(self.other_justification_id, ids)
        self.assertIn(self.justification_a_id, ids)

    def test_n1_cannot_download_other_department_justification_document(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(
            f"{API}/justifications/{self.other_justification_id}/document/"
        )
        self.assertEqual(response.status_code, 403)

    def test_n1_can_download_own_department_justification_document(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/justifications/{self.justification_a_id}/document/")
        self.assertEqual(response.status_code, 200)

    def test_n1_cannot_read_other_department_sessions(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/sessions/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {item["id"] for item in response.data}
        self.assertNotIn(self.other_session_id, ids)
        self.assertTrue(ids)

    def test_n1_cannot_read_other_department_counters(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/counters/")
        self.assertEqual(response.status_code, 200, response.data)
        pairs = {(item["student"], item["module"]) for item in response.data}
        self.assertNotIn((self.other_student.pk, self.other_module.pk), pairs)
        self.assertIn((self.student1.pk, self.module.pk), pairs)

    def test_n1_cannot_read_other_department_alerts(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/alerts/")
        self.assertEqual(response.status_code, 200, response.data)
        modules = {item["module"] for item in response.data}
        self.assertNotIn(self.other_module.pk, modules)
        students = {item["student"] for item in response.data}
        self.assertIn(self.student1.pk, students)

    def test_n1_cannot_read_other_department_exclusions(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/exclusions/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {item["id"] for item in response.data}
        self.assertNotIn(self.other_case_id, ids)

    def test_n1_cannot_download_other_department_exclusion_document(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/exclusions/{self.other_case_id}/document/")
        self.assertEqual(response.status_code, 403)

    def test_n1_cannot_read_other_department_reports(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/reports/")
        self.assertEqual(response.status_code, 200, response.data)
        student_ids = {row["student_id"] for row in response.data["students"]}
        self.assertNotIn(self.other_student.pk, student_ids)
        self.assertIn(self.student1.pk, student_ids)
        self.assertNotIn(
            self.other_module.pk,
            {alert["module_id"] for alert in response.data["alerts"]},
        )
        self.assertNotIn(
            self.other_module.pk,
            {decision["module_id"] for decision in response.data["decisions"]},
        )

    # -- N2 : perimetre faculte -------------------------------------------
    def test_n2_cannot_read_another_faculty_records(self):
        self.client.force_authenticate(self.n2)

        counters = self.client.get(f"{API}/counters/")
        self.assertEqual(counters.status_code, 200, counters.data)
        self.assertNotIn(
            (self.other_student.pk, self.other_module.pk),
            {(item["student"], item["module"]) for item in counters.data},
        )
        self.assertIn(
            (self.student1.pk, self.module.pk),
            {(item["student"], item["module"]) for item in counters.data},
        )

        sessions = self.client.get(f"{API}/sessions/")
        self.assertNotIn(self.other_session_id, {item["id"] for item in sessions.data})

        justifications = self.client.get(f"{API}/justifications/")
        self.assertNotIn(
            self.other_justification_id, {item["id"] for item in justifications.data}
        )

        cases = self.client.get(f"{API}/exclusions/")
        self.assertNotIn(self.other_case_id, {item["id"] for item in cases.data})

        report = self.client.get(f"{API}/reports/")
        self.assertNotIn(
            self.other_student.pk,
            {row["student_id"] for row in report.data["students"]},
        )

    # -- A2 : perimetre des affectations ----------------------------------
    def test_teacher_cannot_read_counters_for_unassigned_modules(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/counters/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual({item["module"] for item in response.data}, {self.module.pk})

    def test_teacher_cannot_read_alerts_for_unassigned_modules(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/alerts/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual({item["module"] for item in response.data}, {self.module.pk})

    def test_teacher_cannot_read_other_department_justifications(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/justifications/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {item["id"] for item in response.data}
        self.assertNotIn(self.other_justification_id, ids)
        self.assertIn(self.justification_a_id, ids)

    def test_teacher_cannot_download_other_department_justification_document(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(
            f"{API}/justifications/{self.other_justification_id}/document/"
        )
        self.assertEqual(response.status_code, 403)

    def test_teacher_still_reads_assigned_module_counters(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/counters/", {"module_id": self.module.pk})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data)
        self.assertEqual(response.data[0]["student"], self.student1.pk)

    def test_teacher_still_reads_assigned_module_reports(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/reports/")
        self.assertEqual(response.status_code, 200, response.data)
        student_ids = {row["student_id"] for row in response.data["students"]}
        self.assertIn(self.student1.pk, student_ids)
        self.assertNotIn(self.other_student.pk, student_ids)

    # -- N3 : acces global -------------------------------------------------
    def test_n3_keeps_global_access(self):
        self.client.force_authenticate(self.n3)

        counters = self.client.get(f"{API}/counters/")
        pairs = {(item["student"], item["module"]) for item in counters.data}
        self.assertIn((self.other_student.pk, self.other_module.pk), pairs)
        self.assertIn((self.student1.pk, self.module.pk), pairs)

        sessions = self.client.get(f"{API}/sessions/")
        self.assertIn(self.other_session_id, {item["id"] for item in sessions.data})

        report = self.client.get(f"{API}/reports/")
        self.assertIn(
            self.other_student.pk, {row["student_id"] for row in report.data["students"]}
        )

    # -- A1 : etudiant -----------------------------------------------------
    def test_student_sees_only_own_records(self):
        self.client.force_authenticate(self.student1)

        counters = self.client.get(f"{API}/counters/")
        self.assertTrue(counters.data)
        self.assertEqual({item["student"] for item in counters.data}, {self.student1.pk})

        alerts = self.client.get(f"{API}/alerts/")
        self.assertEqual({item["student"] for item in alerts.data}, {self.student1.pk})

        report = self.client.get(f"{API}/reports/")
        self.assertEqual(report.status_code, 403)

    def test_student_cannot_download_another_students_justification(self):
        self.client.force_authenticate(self.student1)
        response = self.client.get(
            f"{API}/justifications/{self.other_justification_id}/document/"
        )
        self.assertEqual(response.status_code, 403)

    # -- Non-regression : decisions autorisees -----------------------------
    def test_n1_can_still_review_own_department_justification(self):
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"{API}/justifications/{self.justification_a_id}/decision/",
            {"action": "ACCEPT"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "ACCEPTED")

    def test_teacher_can_still_manage_own_session(self):
        session_id = self.open_session(slot="CR900")
        response = self.mark(session_id, self.student1.matricule)
        self.assertEqual(response.status_code, 201, response.data)
        close = self.close_session(session_id)
        self.assertEqual(close.status_code, 200, close.data)

    def test_a3_and_a1_forbidden_on_reports(self):
        a3 = self.make_user("A3LOG", "A3", "Logistique")
        for user in (self.student1, a3):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(f"{API}/reports/").status_code, 403)
            self.assertEqual(self.client.get(f"{API}/reports/?export=csv").status_code, 403)

    def test_teacher_cannot_query_other_teacher_module_or_group_reports(self):
        self.client.force_authenticate(self.teacher)
        self.assertEqual(
            self.client.get(f"{API}/reports/", {"module_id": self.other_module.pk}).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(f"{API}/reports/", {"group_id": self.other_program.pk}).status_code,
            403,
        )

    def test_only_n1_can_approve_or_reject_alerts_and_justifications(self):
        from attendance.models import AttendanceAlert

        alert = AttendanceAlert.objects.filter(module=self.module).first()
        self.assertIsNotNone(alert)
        alert_url = f"{API}/alerts/{alert.pk}/decision/"
        report_decision_url = f"{API}/reports/decision/"

        # A1, A2, A3, N2, N3 sont refuses (403)
        a3 = self.make_user("A3DEC", "A3", "Support")
        for forbidden_user in (self.student1, self.teacher, a3, self.n2, self.n3):
            self.client.force_authenticate(forbidden_user)
            self.assertEqual(
                self.client.post(alert_url, {"action": "APPROVE"}, format="json").status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    f"{API}/justifications/{self.justification_a_id}/decision/",
                    {"action": "ACCEPT"},
                    format="json",
                ).status_code,
                403,
            )

        # N1 d'un autre departement refuse (403)
        self.client.force_authenticate(self.other_n1)
        self.assertEqual(
            self.client.post(alert_url, {"action": "APPROVE"}, format="json").status_code,
            403,
        )

        # N1 du departement : Rejet sans motif -> 400
        self.client.force_authenticate(self.n1)
        bad_reject = self.client.post(alert_url, {"action": "REJECT"}, format="json")
        self.assertEqual(bad_reject.status_code, 400)

        # N1 du departement : Approbation -> 200
        ok = self.client.post(
            report_decision_url,
            {"item_type": "alert", "item_id": alert.pk, "action": "APPROVE"},
            format="json",
        )
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertEqual(ok.data["review_status"], "APPROVED")
        self.assertEqual(ok.data["reviewed_by"], self.n1.pk)
