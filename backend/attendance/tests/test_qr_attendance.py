from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile

from attendance import qr as qr_module
from attendance.constants import AttendanceMethod, AttendanceStatus
from attendance.models import AttendanceRecord
from attendance.tests.base import API, BaseAttendanceTest


class QrAttendanceTests(BaseAttendanceTest):
    def start_qr(self, session_id: int):
        self.client.force_authenticate(self.teacher)
        return self.client.post(f"{API}/sessions/{session_id}/qr/start/", {}, format="json")

    def current_token(self, session_id: int) -> str:
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"{API}/sessions/{session_id}/qr/")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data["token"]

    def scan(self, token: str, user=None):
        self.client.force_authenticate(user or self.student1)
        return self.client.post(f"{API}/qr/scan/", {"token": token}, format="json")

    def test_start_returns_token_svg_and_rotation_metadata(self):
        session_id = self.open_session()
        response = self.start_qr(session_id)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("token", response.data)
        self.assertEqual(response.data["rotation_seconds"], 20)
        self.assertGreaterEqual(response.data["expires_in"], 1)
        self.assertEqual(response.data["registered"], 0)
        self.assertIsNotNone(response.data["svg"])
        self.assertIn("<svg", response.data["svg"])

    def test_token_rotates_every_twenty_seconds(self):
        """RG-10 : le jeton QR tourne toutes les 20 secondes."""
        from django.utils import timezone

        session_id = self.open_session()
        self.start_qr(session_id)
        session = self.session_model(session_id)
        seconds = qr_module.rotation_seconds()
        self.assertEqual(seconds, 20)
        # Creneau aligne : le test ne depend pas de l'heure de passage.
        moment = timezone.now().replace(microsecond=0)
        aligned = moment - timedelta(seconds=int(moment.timestamp()) % seconds)
        current = qr_module.token_state(session, now=aligned)["token"]
        same_window = qr_module.token_state(
            session, now=aligned + timedelta(seconds=seconds - 1)
        )["token"]
        later = qr_module.token_state(session, now=aligned + timedelta(seconds=seconds))["token"]
        self.assertEqual(current, same_window)
        self.assertNotEqual(current, later)
        self.assertTrue(qr_module.verify_token(session, current)[0])

    def test_expired_token_is_rejected(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        session = self.session_model(session_id)
        stale = qr_module.make_token(session, now=self.now_offset(-40))
        response = self.scan(stale)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_student_scan_registers_qr_attendance(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        token = self.current_token(session_id)
        response = self.scan(token)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["method"], AttendanceMethod.QR)
        self.assertEqual(response.data["status"], AttendanceStatus.PRESENT)

        record = AttendanceRecord.objects.get()
        self.assertEqual(record.student, self.student1)
        self.assertEqual(record.method, AttendanceMethod.QR)
        self.assertEqual(record.marked_by, self.student1)
        self.assertEqual(record.matricule, "MAT001")
        self.assertEqual(response.data["registered"], 1)

    def test_duplicate_scan_is_rejected(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        self.assertEqual(self.scan(self.current_token(session_id)).status_code, 201)
        duplicate = self.scan(self.current_token(session_id))
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_student_outside_group_cannot_scan(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        response = self.scan(self.current_token(session_id), user=self.outsider)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_tampered_token_is_rejected(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        token = self.current_token(session_id)
        session_part, slot, _signature = token.split(".")
        tampered = f"{session_part}.{slot}.AAAAAAAAAAAAAA"
        response = self.scan(tampered)
        self.assertEqual(response.status_code, 400)

    def test_scan_after_qr_close_is_rejected(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        token = self.current_token(session_id)
        self.client.force_authenticate(self.teacher)
        close = self.client.post(f"{API}/sessions/{session_id}/qr/close/", {}, format="json")
        self.assertEqual(close.status_code, 200)
        response = self.scan(token)
        self.assertEqual(response.status_code, 409)

    def test_teacher_cannot_scan(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        response = self.scan(self.current_token(session_id), user=self.teacher)
        self.assertEqual(response.status_code, 403)

    def test_image_upload_is_refused(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        token = self.current_token(session_id)
        upload = SimpleUploadedFile("capture.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
        self.client.force_authenticate(self.student1)
        response = self.client.post(
            f"{API}/qr/scan/",
            {"token": token, "capture": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_qr_state_requires_owner(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        self.client.force_authenticate(self.other_teacher)
        response = self.client.get(f"{API}/sessions/{session_id}/qr/")
        self.assertEqual(response.status_code, 403)

    def test_tokens_are_scoped_to_their_session(self):
        first = self.open_session()
        second = self.open_session()
        self.start_qr(first)
        self.start_qr(second)
        first_session = self.session_model(first)
        token_for_second = qr_module.token_state(self.session_model(second))["token"]
        verified, reason = qr_module.verify_token(first_session, token_for_second)
        self.assertFalse(verified)
        self.assertEqual(reason, "WRONG_SESSION")

    def test_old_token_within_grace_window_is_still_accepted(self):
        session_id = self.open_session()
        self.start_qr(session_id)
        session = self.session_model(session_id)
        previous = qr_module.make_token(session, now=self.now_offset(-10))
        self.assertTrue(qr_module.verify_token(session, previous)[0])
        self.assertFalse(
            qr_module.verify_token(
                session, qr_module.make_token(session, now=self.now_offset(-40))
            )[0]
        )
        self.assertTrue(
            qr_module.verify_token(
                session,
                qr_module.make_token(
                    session, now=self.now_offset(timedelta(seconds=0).total_seconds())
                ),
            )[0]
        )
