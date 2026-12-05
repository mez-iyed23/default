"""RG-09 : fenetre horaire d'ouverture de la feuille et du scan QR.

La feuille s'ouvre et les scans sont acceptes du debut planifie de la seance
jusqu'a 15 minutes apres, borne incluse (``debut + 15 min`` accepte,
``debut + 15 min + 1 s`` refuse). ``timezone.now`` est fige dans ces tests :
aucun resultat ne depend de l'heure reelle d'execution et aucun test n'attend.
"""
from contextlib import contextmanager
from datetime import datetime, time, timedelta
from unittest.mock import patch

from academic_structure.models import TeachingAssignment
from attendance import qr as qr_module
from attendance.models import AttendanceRecord, AttendanceSession
from attendance.tests.base import API, BaseAttendanceTest
from django.utils import timezone

SLOT = "08:00-09:30"


def aware(day, clock):
    return timezone.make_aware(
        datetime.combine(day, clock), timezone.get_current_timezone()
    )


@contextmanager
def frozen(moment):
    """Fige ``timezone.now`` (aucune attente reelle, bornes exactes)."""
    with patch("django.utils.timezone.now", return_value=moment):
        yield


class AttendanceWindowTests(BaseAttendanceTest):
    """RG-09 : [debut planifie, debut + 15 minutes]."""

    def setUp(self):
        super().setUp()
        self.day = timezone.localdate()
        self.start = aware(self.day, time(8, 0))
        self.deadline = self.start + timedelta(minutes=15)

    # ---------------------------------------------------------------- outils
    def post_open(self, *, user=None, moment, **overrides):
        payload = self.session_payload(session_date=self.day.isoformat(), slot=SLOT)
        payload.update(overrides)
        with frozen(moment):
            self.client.force_authenticate(user or self.teacher)
            return self.client.post(f"{API}/sessions/", payload, format="json")

    def open_in_window(self, offset=timedelta(0)):
        response = self.post_open(moment=self.start + offset)
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def start_qr(self, session_id: int):
        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            f"{API}/sessions/{session_id}/qr/start/", {}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)

    def token_at(self, session_id: int, moment) -> str:
        with frozen(moment):
            self.client.force_authenticate(self.teacher)
            response = self.client.get(f"{API}/sessions/{session_id}/qr/")
            self.assertEqual(response.status_code, 200, response.data)
            return response.data["token"]

    def scan(self, token: str, *, moment, user=None):
        with frozen(moment):
            self.client.force_authenticate(user or self.student1)
            return self.client.post(
                f"{API}/qr/scan/", {"token": token}, format="json"
            )

    # -------------------------------------------------------------- ouverture
    def test_opening_before_the_scheduled_start_is_rejected(self):
        response = self.post_open(moment=self.start - timedelta(minutes=1))
        self.assertEqual(response.status_code, 409, response.data)
        self.assertIn("pas encore commence", str(response.data))
        self.assertFalse(AttendanceSession.objects.exists())

    def test_opening_exactly_at_the_scheduled_start_is_allowed(self):
        response = self.post_open(moment=self.start)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["slot"], SLOT)

    def test_opening_inside_the_fifteen_minute_window_is_allowed(self):
        response = self.post_open(moment=self.start + timedelta(minutes=7))
        self.assertEqual(response.status_code, 201, response.data)

    def test_opening_exactly_at_the_deadline_is_allowed(self):
        response = self.post_open(moment=self.deadline)
        self.assertEqual(response.status_code, 201, response.data)

    def test_opening_immediately_after_the_deadline_is_rejected(self):
        response = self.post_open(moment=self.deadline + timedelta(seconds=1))
        self.assertEqual(response.status_code, 409, response.data)
        self.assertIn("15 minutes", str(response.data))
        self.assertFalse(AttendanceSession.objects.exists())

    def test_existing_sheet_is_still_returned_after_the_deadline(self):
        """Rouvrir une feuille deja ouverte n'est pas une ouverture (idempotence)."""
        session_id = self.open_in_window()
        response = self.post_open(moment=self.deadline + timedelta(hours=1))
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["id"], session_id)
        self.assertEqual(AttendanceSession.objects.count(), 1)

    def test_sheet_without_a_scheduled_time_is_not_window_restricted(self):
        """Feuille libre (creneau arbitraire) : aucun horaire planifie a borner."""
        for moment, slot in (
            (self.start - timedelta(hours=2), "CR001"),
            (self.start + timedelta(hours=2), "CR002"),
        ):
            response = self.post_open(moment=moment, slot=slot)
            self.assertEqual(response.status_code, 201, response.data)

    # ------------------------------------------------------------------- scan
    def test_scan_before_the_scheduled_start_is_rejected(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.start - timedelta(seconds=1)
        response = self.scan(self.token_at(session_id, moment), moment=moment)
        self.assertEqual(response.status_code, 409, response.data)
        self.assertIn("pas encore commence", str(response.data))
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_scan_inside_the_window_is_accepted(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.start + timedelta(minutes=10)
        response = self.scan(self.token_at(session_id, moment), moment=moment)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["method"], "QR")

    def test_scan_exactly_at_the_deadline_is_accepted(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        response = self.scan(
            self.token_at(session_id, self.deadline), moment=self.deadline
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_scan_immediately_after_the_deadline_is_rejected(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.deadline + timedelta(seconds=1)
        response = self.scan(self.token_at(session_id, moment), moment=moment)
        self.assertEqual(response.status_code, 409, response.data)
        self.assertIn("15 minutes", str(response.data))
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_expired_token_is_still_rejected_inside_the_window(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.start + timedelta(minutes=5)
        stale = qr_module.make_token(
            self.session_model(session_id), now=moment - timedelta(seconds=40)
        )
        response = self.scan(stale, moment=moment)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("expire", str(response.data).lower())
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_invalid_signature_is_still_rejected_inside_the_window(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.start + timedelta(minutes=2)
        session_part, slot, _signature = self.token_at(session_id, moment).split(".")
        response = self.scan(
            f"{session_part}.{slot}.AAAAAAAAAAAAAA", moment=moment
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_duplicate_scan_is_still_rejected_inside_the_window(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        first = self.start + timedelta(minutes=1)
        self.assertEqual(
            self.scan(self.token_at(session_id, first), moment=first).status_code, 201
        )
        second = self.start + timedelta(minutes=2)
        duplicate = self.scan(self.token_at(session_id, second), moment=second)
        self.assertEqual(duplicate.status_code, 409, duplicate.data)
        self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_student_outside_the_group_is_still_rejected_inside_the_window(self):
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.start + timedelta(minutes=3)
        response = self.scan(
            self.token_at(session_id, moment), moment=moment, user=self.outsider
        )
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_student_outside_the_group_is_rejected_outside_the_window(self):
        """L'autorisation prime sur la fenetre : 403 avant et apres la seance."""
        session_id = self.open_in_window()
        self.start_qr(session_id)
        for moment in (
            self.start - timedelta(seconds=1),
            self.deadline + timedelta(minutes=5),
        ):
            response = self.scan(
                self.token_at(session_id, moment), moment=moment, user=self.outsider
            )
            self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_invalid_signature_outside_the_window_is_still_rejected(self):
        """Hors fenetre, un jeton invalide reste un 400 (pas un 409 trompeur)."""
        session_id = self.open_in_window()
        self.start_qr(session_id)
        moment = self.deadline + timedelta(minutes=5)
        session_part, slot, _signature = self.token_at(session_id, moment).split(".")
        response = self.scan(f"{session_part}.{slot}.AAAAAAAAAAAAAA", moment=moment)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    # --------------------------------------------------------------- autorite
    def test_other_teacher_cannot_open_a_sheet_of_the_session_teacher(self):
        TeachingAssignment.objects.create(
            teacher=self.other_teacher, module=self.module, academic_year=self.year
        )
        self.assertEqual(self.post_open(moment=self.start).status_code, 201)
        response = self.post_open(user=self.other_teacher, moment=self.start)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(AttendanceSession.objects.count(), 1)

    def test_other_teacher_cannot_close_a_sheet_of_the_session_teacher(self):
        session_id = self.open_in_window()
        response = self.close_session(session_id, user=self.other_teacher)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertTrue(AttendanceSession.objects.get(pk=session_id).is_open)
