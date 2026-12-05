from datetime import date, timedelta

from attendance.constants import AbsenceState, JustificationStatus
from attendance.models import AttendanceRecord, Justification
from attendance.tests.base import API, BaseAttendanceTest
from notifications.models import Notification


class JustificationTests(BaseAttendanceTest):
    def setUp(self):
        super().setUp()
        self.absences_for(self.student1, 1)
        self.record = self.records_of(self.student1)[0]

    def test_student_can_submit_pdf_within_deadline(self):
        response = self.submit_justification(self.record.pk)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], JustificationStatus.PENDING)
        self.assertEqual(response.data["matricule"], "MAT001")
        self.assertEqual(response.data["module_id"], self.module.pk)

        justification = Justification.objects.get(pk=response.data["id"])
        self.assertEqual(justification.student, self.student1)
        self.assertEqual(justification.status, JustificationStatus.PENDING)
        self.assertTrue(justification.document.name.endswith(".pdf"))
        self.assertTrue(
            justification.document.name.startswith("attendance/justifications/")
        )

        self.record.refresh_from_db()
        self.assertEqual(self.record.absence_state, AbsenceState.PENDING)

    def test_pending_justification_is_excluded_from_counters(self):
        self.submit_justification(self.record.pk)
        counter = next(row for row in self.counters() if row["student"] == self.student1.pk)
        self.assertEqual(counter["pending_count"], 1)
        self.assertEqual(counter["justified_count"], 0)
        self.assertEqual(counter["unjustified_count"], 0)

    def test_duplicate_justification_is_rejected(self):
        self.assertEqual(self.submit_justification(self.record.pk).status_code, 201)
        duplicate = self.submit_justification(self.record.pk)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(Justification.objects.count(), 1)

    def test_non_pdf_file_is_rejected(self):
        response = self.submit_justification(
            self.record.pk, content=b"maladie", name="maladie.txt"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Justification.objects.count(), 0)

    def test_fake_pdf_is_rejected(self):
        response = self.submit_justification(self.record.pk, content=b"PK\x03\x04 archive")
        self.assertEqual(response.status_code, 400)
        self.assertIn("document", response.data["error"]["details"])

    def test_deadline_is_three_working_days_after_absence(self):
        late_session = self.absences_for(
            self.student2, 1, session_date=date.today() - timedelta(days=10)
        )
        record = self.records_of(self.student2)[0]
        response = self.submit_justification(record.pk, user=self.student2)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Justification.objects.count(), 0)
        self.assertTrue(late_session)

    def test_deadline_skips_friday_and_saturday(self):
        """CDC M2 : 3 jours ouvres, semaine dimanche-jeudi (RG-01)."""
        from attendance.services.justifications import add_working_days, deadline_for

        # Jeudi 2026-01-01 -> ven 02 / sam 03 chomes -> dim 04, lun 05, mar 06.
        thursday = date(2026, 1, 1)
        self.assertEqual(thursday.weekday(), 3)
        self.assertEqual(add_working_days(thursday, 3), date(2026, 1, 6))
        # Dimanche 2026-01-04 -> lun 05, mar 06, mer 07.
        self.assertEqual(add_working_days(date(2026, 1, 4), 3), date(2026, 1, 7))

        session_id = self.absences_for(self.student2, 1, session_date=thursday)[0]
        record = self.records_of(self.student2)[0]
        self.assertEqual(deadline_for(record).date(), date(2026, 1, 6))
        self.assertTrue(session_id)

    def test_student_cannot_justify_someone_else_absence(self):
        response = self.submit_justification(self.record.pk, user=self.student2)
        self.assertEqual(response.status_code, 403)

    def test_n1_accept_marks_absence_justified_and_notifies(self):
        justification_id = self.submit_justification(self.record.pk).data["id"]
        Notification.objects.all().delete()

        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"{API}/justifications/{justification_id}/decision/",
            {"action": "ACCEPT"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], JustificationStatus.ACCEPTED)
        self.assertEqual(response.data["decided_by"], self.n1.pk)

        self.record.refresh_from_db()
        self.assertEqual(self.record.absence_state, AbsenceState.JUSTIFIED)

        counter = next(row for row in self.counters() if row["student"] == self.student1.pk)
        self.assertEqual(counter["justified_count"], 1)
        self.assertEqual(counter["unjustified_count"], 0)
        self.assertEqual(counter["pending_count"], 0)

        recipients = set(
            Notification.objects.values_list("recipient_id", flat=True)
        )
        self.assertIn(self.student1.pk, recipients)
        self.assertIn(self.teacher.pk, recipients)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student1, category="academique"
            ).exists()
        )

    def test_n1_reject_requires_reason(self):
        justification_id = self.submit_justification(self.record.pk).data["id"]
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"{API}/justifications/{justification_id}/decision/",
            {"action": "REJECT"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("reason", response.data["error"]["details"])

    def test_n1_reject_keeps_absence_unjustified(self):
        justification_id = self.submit_justification(self.record.pk).data["id"]
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"{API}/justifications/{justification_id}/decision/",
            {"action": "REJECT", "reason": "Certificat illisible"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], JustificationStatus.REJECTED)
        self.assertEqual(response.data["rejection_reason"], "Certificat illisible")

        self.record.refresh_from_db()
        self.assertEqual(self.record.absence_state, AbsenceState.UNJUSTIFIED)

        counter = next(row for row in self.counters() if row["student"] == self.student1.pk)
        self.assertEqual(counter["unjustified_count"], 1)
        self.assertEqual(counter["justified_count"], 0)

    def test_decision_cannot_be_replayed(self):
        justification_id = self.submit_justification(self.record.pk).data["id"]
        self.client.force_authenticate(self.n1)
        url = f"{API}/justifications/{justification_id}/decision/"
        self.assertEqual(
            self.client.post(url, {"action": "ACCEPT"}, format="json").status_code, 200
        )
        second = self.client.post(url, {"action": "REJECT", "reason": "trop tard"}, format="json")
        self.assertEqual(second.status_code, 400)

    def test_teacher_and_student_cannot_decide(self):
        justification_id = self.submit_justification(self.record.pk).data["id"]
        url = f"{API}/justifications/{justification_id}/decision/"
        self.client.force_authenticate(self.teacher)
        self.assertEqual(
            self.client.post(url, {"action": "ACCEPT"}, format="json").status_code, 403
        )
        self.client.force_authenticate(self.student1)
        self.assertEqual(
            self.client.post(url, {"action": "ACCEPT"}, format="json").status_code, 403
        )

    def test_document_is_only_readable_by_authorised_users(self):
        justification_id = self.submit_justification(self.record.pk).data["id"]
        url = f"{API}/justifications/{justification_id}/document/"

        self.client.force_authenticate(self.n1)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

        self.client.force_authenticate(self.student2)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_authenticate(self.student1)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_n1_review_list_filters_pending_requests(self):
        self.submit_justification(self.record.pk)
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/justifications/", {"status": "PENDING"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["matricule"], "MAT001")

        self.client.force_authenticate(self.teacher)
        teacher_view = self.client.get(f"{API}/justifications/")
        self.assertEqual(teacher_view.status_code, 200)
        self.assertEqual(len(teacher_view.data), 1)

    def test_absent_records_are_listed_for_the_student(self):
        self.client.force_authenticate(self.student1)
        response = self.client.get(f"{API}/me/absences/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 1)
        absence = response.data["absences"][0]
        self.assertTrue(absence["can_submit"])
        self.assertIsNone(absence["justification"])
        self.assertEqual(absence["module_id"], self.module.pk)

        self.assertEqual(AttendanceRecord.objects.filter(student=self.student1).count(), 1)
