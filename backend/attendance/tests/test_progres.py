from unittest.mock import patch

from django.test import override_settings

from attendance.constants import AttendanceStatus, ProgresSyncStatus
from attendance.models import AttendanceRecord, ProgresSync
from attendance.tests.base import API, BaseAttendanceTest
from core.exceptions import IntegrationError

PROGRES_MOCK = {"BASE_URL": "https://progres.test", "API_KEY": "k", "PAGE_SIZE": 50}
PROGRES_OFF = {"BASE_URL": "", "API_KEY": "", "PAGE_SIZE": 50}


class ProgresSyncTests(BaseAttendanceTest):
    def test_absences_are_queued_with_stable_idempotency_keys(self):
        self.absences_for(self.student1, 2)
        queued = ProgresSync.objects.all()
        self.assertEqual(queued.count(), 2)
        keys = set(queued.values_list("idempotency_key", flat=True))
        records = AttendanceRecord.objects.filter(status=AttendanceStatus.ABSENT)
        for record in records:
            self.assertIn(f"attendance-{record.pk}-ABSENT", keys)

    def test_present_records_are_not_sent_to_progres(self):
        session_id = self.open_session(student_ids=[self.student1.pk])
        self.mark(session_id, "MAT001", AttendanceStatus.PRESENT)
        self.close_session(session_id)
        self.assertEqual(ProgresSync.objects.count(), 0)

    @override_settings(PROGRES=PROGRES_OFF)
    def test_sync_without_configuration_is_skipped_but_attendance_works(self):
        self.absences_for(self.student1, 1)
        self.client.force_authenticate(self.n1)
        response = self.client.post(f"{API}/progres/sync/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["configured"])
        self.assertEqual(response.data["skipped"], 1)
        self.assertEqual(ProgresSync.objects.get().status, ProgresSyncStatus.SKIPPED)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    @override_settings(PROGRES=PROGRES_MOCK)
    def test_successful_sync_marks_records_as_sent(self):
        self.absences_for(self.student1, 1)
        self.client.force_authenticate(self.n1)
        with patch(
            "attendance.services.progres.AttendanceProgresClient.push_absence",
            return_value="EXT-42",
        ) as sender:
            response = self.client.post(f"{API}/progres/sync/", {}, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["sent"], 1)
        sync = ProgresSync.objects.get()
        self.assertEqual(sync.status, ProgresSyncStatus.SENT)
        self.assertEqual(sync.external_id, "EXT-42")
        self.assertIsNotNone(sync.sent_at)
        self.assertEqual(sender.call_count, 1)
        # La cle d'idempotence est transmise a l'API PROGRES.
        self.assertEqual(sender.call_args.args[1], sync.idempotency_key)

    @override_settings(PROGRES=PROGRES_MOCK)
    def test_failure_schedules_a_retry_without_breaking_attendance(self):
        self.absences_for(self.student1, 1)
        self.client.force_authenticate(self.n1)
        with patch(
            "attendance.services.progres.AttendanceProgresClient.push_absence",
            side_effect=IntegrationError("PROGRES indisponible"),
        ):
            response = self.client.post(f"{API}/progres/sync/", {}, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["failed"], 1)
        sync = ProgresSync.objects.get()
        self.assertEqual(sync.status, ProgresSyncStatus.FAILED)
        self.assertEqual(sync.attempts, 1)
        self.assertIn("PROGRES indisponible", sync.last_error)
        self.assertIsNotNone(sync.next_attempt_at)

        # Une seconde synchronisation immediate respecte le backoff.
        with patch(
            "attendance.services.progres.AttendanceProgresClient.push_absence",
            return_value="EXT-1",
        ):
            retry = self.client.post(f"{API}/progres/sync/", {}, format="json")
        self.assertEqual(retry.data["sent"], 0)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    @override_settings(PROGRES=PROGRES_MOCK)
    def test_status_endpoint_reports_counts(self):
        self.absences_for(self.student1, 1)
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/progres/status/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["configured"])
        self.assertEqual(response.data["counts"][ProgresSyncStatus.PENDING], 1)
        self.assertEqual(len(response.data["items"]), 1)

    def test_student_cannot_trigger_synchronisation(self):
        self.client.force_authenticate(self.student1)
        response = self.client.post(f"{API}/progres/sync/", {}, format="json")
        self.assertEqual(response.status_code, 403)
