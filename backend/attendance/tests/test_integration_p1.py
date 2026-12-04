"""Tests d'integration P3 <-> socle P1 (contrats reels).

Ils verifient que le module presences s'appuie effectivement sur :
  * les inscriptions ``academic_structure.StudentEnrollment`` ;
  * les affectations ``TeachingAssignment`` ;
  * les portees de role ``authorization.UserRole`` (N1/N2 par departement/faculte) ;
  * ``notifications.Notification`` et ``audit.AuditEvent``.
"""
from datetime import date

from academic_structure.models import Department, Faculty
from attendance.models import AttendanceAlert
from attendance.tests.base import API, BaseAttendanceTest
from audit.models import AuditEvent
from notifications.models import Notification


class SharedContractTests(BaseAttendanceTest):
    def test_roster_is_built_from_student_enrollments(self):
        session_id = self.open_session()
        self.client.force_authenticate(self.teacher)
        payload = self.client.get(f"{API}/sessions/{session_id}/roster/").data
        ids = {student["student_id"] for student in payload["students"]}
        self.assertEqual(ids, {self.student1.pk, self.student2.pk, self.student3.pk})

    def test_unenrolled_student_never_appears_in_the_roster(self):
        session_id = self.open_session()
        self.client.force_authenticate(self.teacher)
        payload = self.client.get(f"{API}/sessions/{session_id}/roster/").data
        self.assertNotIn(self.outsider.pk, {s["student_id"] for s in payload["students"]})

    def test_teacher_must_have_a_teaching_assignment(self):
        self.client.force_authenticate(self.other_teacher)
        response = self.client.post(
            f"{API}/sessions/", self.session_payload(), format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertIn("affecte", str(response.data).lower())

    def test_superuser_can_open_any_module_session(self):
        admin = self.make_user("ADMIN1")
        admin.is_superuser = True
        admin.is_staff = True
        admin.save(update_fields=["is_superuser", "is_staff"])
        self.client.force_authenticate(admin)
        response = self.client.post(
            f"{API}/sessions/", self.session_payload(), format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_n1_from_another_department_cannot_review(self):
        other_faculty = Faculty.objects.create(code="FSE", name="Autre faculte")
        other_department = Department.objects.create(
            faculty=other_faculty, code="MATH", name="Mathematiques"
        )
        outsider_n1 = self.make_user(
            "N1MATH", "N1", "Dept Maths", department=other_department
        )

        self.absences_for(self.student1, 1)
        record = self.records_of(self.student1)[0]
        justification_id = self.submit_justification(record.pk).data["id"]

        self.client.force_authenticate(outsider_n1)
        response = self.client.post(
            f"{API}/justifications/{justification_id}/decision/",
            {"action": "ACCEPT"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_n2_from_another_faculty_cannot_confirm_exclusion(self):
        other_faculty = Faculty.objects.create(code="FSE", name="Autre faculte")
        outsider_n2 = self.make_user("N2FSE", "N2", "Autre fac", faculty=other_faculty)

        self.absences_for(self.student1, 3)
        self.client.force_authenticate(self.n1)
        case = self.client.post(
            f"{API}/exclusions/",
            {
                "student_id": self.student1.pk,
                "module_id": self.module.pk,
                "reason": "Absences repetees non justifiees.",
            },
            format="json",
        )
        self.assertEqual(case.status_code, 201, case.data)

        self.client.force_authenticate(outsider_n2)
        response = self.client.post(
            f"{API}/exclusions/{case.data['id']}/decision/",
            {"action": "CONFIRM"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_decision_notifies_through_shared_notification_service(self):
        self.absences_for(self.student1, 1)
        record = self.records_of(self.student1)[0]
        justification_id = self.submit_justification(record.pk).data["id"]
        Notification.objects.all().delete()

        self.client.force_authenticate(self.n1)
        self.client.post(
            f"{API}/justifications/{justification_id}/decision/",
            {"action": "ACCEPT"},
            format="json",
        )

        notification = Notification.objects.filter(
            recipient=self.student1, category="academique"
        ).first()
        self.assertIsNotNone(notification)
        self.assertEqual(notification.target_type, "attendance")
        self.assertEqual(notification.level, "success")

    def test_threshold_alert_reaches_real_n1_and_n2_grants(self):
        Notification.objects.all().delete()
        self.absences_for(self.student1, 3)

        self.assertTrue(AttendanceAlert.objects.filter(student=self.student1).exists())
        recipients = set(Notification.objects.values_list("recipient_id", flat=True))
        self.assertIn(self.student1.pk, recipients)
        self.assertIn(self.n1.pk, recipients)
        self.assertIn(self.n2.pk, recipients)

    def test_actions_are_audited_in_the_shared_audit_log(self):
        session_id = self.open_session()
        self.close_session(session_id)

        events = AuditEvent.objects.filter(action__startswith="attendance.")
        self.assertTrue(events.exists())
        self.assertTrue(
            events.filter(action="attendance.session_opened", actor=self.teacher).exists()
        )
        self.assertTrue(events.filter(action="attendance.session_closed").exists())

    def test_session_creation_rejects_a_module_from_another_program(self):
        from academic_structure.models import Module, Program, Semester, TeachingUnit

        other_program = Program.objects.create(
            department=self.department, code="IA", name="Intelligence Artificielle"
        )
        semester = Semester.objects.create(
            program=other_program, academic_year=self.year, number=1
        )
        unit = TeachingUnit.objects.create(
            program=other_program, semester=semester, code="UE9", name="UE IA"
        )
        foreign_module = Module.objects.create(
            teaching_unit=unit, code="ML", name="Machine Learning"
        )

        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            f"{API}/sessions/",
            {
                "module": foreign_module.pk,
                "program": self.program.pk,
                "academic_year": self.year.pk,
                "level": 1,
                "slot": "X1",
                "session_date": date.today().isoformat(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("module", response.data["error"]["details"])
