from attendance.constants import AbsenceState, AttendanceMethod, AttendanceStatus, SessionStatus
from attendance.models import AttendanceRecord
from attendance.tests.base import API, BaseAttendanceTest
from audit.models import AuditEvent


class ManualAttendanceTests(BaseAttendanceTest):
    def test_open_session_snapshots_group_roster(self):
        session_id = self.open_session()
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/sessions/{session_id}/roster/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["students"]), 3)
        self.assertTrue(all(student["status"] is None for student in response.data["students"]))
        self.assertEqual(response.data["registered"], 0)
        # Le roster vient des inscriptions P1, pas du client.
        matricules = {student["matricule"] for student in response.data["students"]}
        self.assertEqual(matricules, {"MAT001", "MAT002", "MAT003"})

    def test_open_session_requires_enrolled_students(self):
        response = self.open_session(level=2, expect=400)
        self.assertIn("roster", response.data["error"]["details"])

    def test_same_seance_reuses_feuille_and_blocks_other_teacher(self):
        payload = self.session_payload(slot="CRE1")
        self.client.force_authenticate(self.teacher)
        created = self.client.post(f"{API}/sessions/", payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        again = self.client.post(f"{API}/sessions/", payload, format="json")
        self.assertEqual(again.status_code, 201, again.data)
        self.assertEqual(created.data["id"], again.data["id"])

        self.client.force_authenticate(self.other_teacher)
        refused = self.client.post(f"{API}/sessions/", payload, format="json")
        self.assertEqual(refused.status_code, 403)

    def test_mark_present_by_matricule(self):
        session_id = self.open_session()
        response = self.mark(session_id, "MAT001", AttendanceStatus.PRESENT)
        self.assertEqual(response.status_code, 201, response.data)
        record = AttendanceRecord.objects.get(pk=response.data["record"]["id"])
        self.assertEqual(record.status, AttendanceStatus.PRESENT)
        self.assertEqual(record.method, AttendanceMethod.MANUAL)
        self.assertEqual(record.marked_by, self.teacher)
        self.assertEqual(record.matricule, "MAT001")
        self.assertEqual(record.absence_state, AbsenceState.NONE)
        self.assertIsNotNone(record.marked_at)
        self.assertEqual(response.data["registered"], 1)

    def test_duplicate_attendance_is_rejected(self):
        session_id = self.open_session()
        self.assertEqual(self.mark(session_id, "MAT001").status_code, 201)
        duplicate = self.mark(session_id, "MAT001", AttendanceStatus.ABSENT)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_student_outside_group_is_rejected(self):
        session_id = self.open_session()
        response = self.mark(session_id, "MAT900")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_student_cannot_register_himself(self):
        session_id = self.open_session()
        response = self.mark(session_id, "MAT001", user=self.student1)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_other_teacher_cannot_mark(self):
        session_id = self.open_session()
        response = self.mark(session_id, "MAT001", user=self.other_teacher)
        self.assertEqual(response.status_code, 403)

    def test_search_by_matricule_or_name(self):
        session_id = self.open_session()
        self.client.force_authenticate(self.teacher)
        by_matricule = self.client.get(
            f"{API}/sessions/{session_id}/roster/", {"q": "MAT002"}
        )
        self.assertEqual(len(by_matricule.data["students"]), 1)
        self.assertEqual(by_matricule.data["students"][0]["matricule"], "MAT002")

        by_name = self.client.get(f"{API}/sessions/{session_id}/roster/", {"q": "amina"})
        self.assertEqual(len(by_name.data["students"]), 1)
        self.assertEqual(by_name.data["students"][0]["student_id"], self.student1.pk)

    def test_bulk_mark_skips_duplicates(self):
        session_id = self.open_session()
        self.mark(session_id, "MAT001")
        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            f"{API}/sessions/{session_id}/records/bulk/",
            {
                "records": [
                    {"matricule": "MAT001", "status": "PRESENT"},
                    {"matricule": "MAT002", "status": "PRESENT"},
                    {"matricule": "MAT003", "status": "ABSENT"},
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["created"], 2)
        self.assertEqual(response.data["duplicates"], ["MAT001"])
        self.assertEqual(AttendanceRecord.objects.count(), 3)

    def test_bulk_mark_rejects_unknown_student_without_partial_write(self):
        session_id = self.open_session()
        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            f"{API}/sessions/{session_id}/records/bulk/",
            {
                "records": [
                    {"matricule": "MAT001", "status": "PRESENT"},
                    {"matricule": "MAT900", "status": "PRESENT"},
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_close_marks_missing_students_absent_and_recalculates(self):
        session_id = self.open_session()
        self.mark(session_id, "MAT001", AttendanceStatus.PRESENT)
        response = self.close_session(session_id)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["created_absent"], 2)
        self.assertEqual(AttendanceRecord.objects.count(), 3)

        session = self.session_model(session_id)
        self.assertEqual(session.status, SessionStatus.CLOSED)
        self.assertIsNotNone(session.closed_at)

        counters = {row["student"]: row for row in self.counters()}
        first = counters[self.student1.pk]
        self.assertEqual(first["total_sessions"], 1)
        self.assertEqual(first["present_count"], 1)
        self.assertEqual(first["absent_count"], 0)
        self.assertEqual(first["attendance_rate"], "100.00")

        second = counters[self.student2.pk]
        self.assertEqual(second["absent_count"], 1)
        self.assertEqual(second["unjustified_count"], 1)

    def test_marking_after_close_is_rejected(self):
        session_id = self.open_session()
        self.close_session(session_id)
        response = self.mark(session_id, "MAT001")
        self.assertEqual(response.status_code, 409)

    def test_audit_trail_is_recorded_in_shared_audit(self):
        session_id = self.open_session()
        self.mark(session_id, "MAT001")
        self.close_session(session_id)
        actions = set(
            AuditEvent.objects.filter(action__startswith="attendance.").values_list(
                "action", flat=True
            )
        )
        self.assertIn("attendance.session_opened", actions)
        self.assertIn("attendance.attendance_marked", actions)
        self.assertIn("attendance.session_closed", actions)

    def test_teacher_only_lists_own_sessions(self):
        self.open_session()
        self.client.force_authenticate(self.other_teacher)
        response = self.client.get(f"{API}/sessions/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_student_cannot_list_sessions(self):
        self.client.force_authenticate(self.student1)
        response = self.client.get(f"{API}/sessions/")
        self.assertEqual(response.status_code, 403)
