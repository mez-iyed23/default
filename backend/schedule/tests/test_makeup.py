"""Bonus - rattrapages."""
from __future__ import annotations

from datetime import date, timedelta

from notifications.models import Notification
from schedule.models import ScheduleSession

from .base import API, ScheduleTestCase


class MakeupTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.original = self.published_id()
        self.as_user(self.n1).post(f"{API}/sessions/{self.original}/cancel/", {"reason": "Malade"}, format="json")
        self.makeup_day = (self.monday + timedelta(days=2)).isoformat()

    def request_makeup(self, user=None, expect=201, **overrides):
        data = {"date": self.makeup_day, "start_time": "13:00", "end_time": "14:30", "reason": "Cours annule", **overrides}
        response = self.as_user(user or self.teacher).post(f"{API}/sessions/{self.original}/makeup/", data, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def test_teacher_request_then_n1_approval(self):
        makeup = self.request_makeup().data
        self.assertEqual(makeup["status"], "REQUESTED")
        self.assertTrue(makeup["is_makeup"])
        self.assertEqual(makeup["original"]["id"], self.original)
        self.assertEqual((makeup["module"], makeup["room"]), (self.module.pk, self.room.pk))
        # Invisible pour les etudiants tant qu'il n'est pas valide.
        self.assertEqual(self.as_user(self.student1).get(f"{API}/sessions/{makeup['id']}/").status_code, 404)
        Notification.objects.all().delete()
        decided = self.as_user(self.n1).post(
            f"{API}/sessions/{makeup['id']}/makeup-decision/", {"action": "APPROVE"}, format="json"
        )
        self.assertEqual(decided.status_code, 200, decided.data)
        self.assertEqual(decided.data["status"], "PUBLISHED")
        recipients = set(
            Notification.objects.filter(title="Seance de rattrapage programmee").values_list("recipient_id", flat=True)
        )
        self.assertEqual(recipients, {self.teacher.pk, self.student1.pk, self.student2.pk})
        self.assertEqual(self.as_user(self.student1).get(f"{API}/sessions/{makeup['id']}/").status_code, 200)
        again = self.as_user(self.n1).post(
            f"{API}/sessions/{makeup['id']}/makeup-decision/", {"action": "APPROVE"}, format="json"
        )
        self.assertEqual(again.status_code, 409)

    def test_rejection_requires_reason_and_frees_the_original(self):
        makeup = self.request_makeup().data["id"]
        client = self.as_user(self.n1)
        self.assertEqual(
            client.post(f"{API}/sessions/{makeup}/makeup-decision/", {"action": "REJECT"}, format="json").status_code,
            400,
        )
        response = client.post(
            f"{API}/sessions/{makeup}/makeup-decision/", {"action": "REJECT", "reason": "Salle occupee"}, format="json"
        )
        self.assertEqual(response.data["status"], "REJECTED")
        self.assertTrue(Notification.objects.filter(recipient=self.teacher, title="Rattrapage refuse").exists())
        self.request_makeup(start_time="15:00", end_time="16:00")  # nouvelle demande possible

    def test_only_one_active_makeup(self):
        self.request_makeup()
        self.request_makeup(expect=409, start_time="16:00", end_time="17:00")

    def test_conflicts_are_checked(self):
        self.create_id(module=self.module_bd.pk, date=self.makeup_day, start_time="13:30", end_time="15:00")
        response = self.request_makeup(expect=409)
        self.assertIn("conflicts", response.data["error"]["details"])

    def test_approval_rechecks_conflicts(self):
        makeup = self.request_makeup().data["id"]
        # Le creneau est pris entre la demande et la validation.
        self.create_id(module=self.module_bd.pk, date=self.makeup_day, start_time="13:00", end_time="14:00")
        response = self.as_user(self.n1).post(
            f"{API}/sessions/{makeup}/makeup-decision/", {"action": "APPROVE"}, format="json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ScheduleSession.objects.get(pk=makeup).status, "REQUESTED")

    def test_permissions_and_preconditions(self):
        self.request_makeup(user=self.teacher2, expect=404)  # pas son cours : seance invisible (pas de fuite)
        self.request_makeup(user=self.student1, expect=403)
        self.request_makeup(expect=400, reason="")
        self.request_makeup(expect=400, date=(date.today() - timedelta(days=1)).isoformat())
        self.request_makeup(expect=400, start_time="15:00", end_time="14:00")
        live = self.published_id(module=self.module_bd.pk, start_time="16:00", end_time="17:00")
        response = self.as_user(self.n1).post(
            f"{API}/sessions/{live}/makeup/",
            {"date": self.makeup_day, "start_time": "08:00", "end_time": "09:00", "reason": "x"},
            format="json",
        )
        self.assertEqual(response.status_code, 409)  # la seance d'origine n'est pas annulee

    def test_n1_schedules_directly(self):
        response = self.request_makeup(user=self.n1, room=self.room2.pk, teacher=self.teacher2.pk)
        self.assertEqual(response.data["status"], "PUBLISHED")
        self.assertEqual((response.data["room"], response.data["teacher"]), (self.room2.pk, self.teacher2.pk))
        teacher_view = self.as_user(self.teacher).get(f"{API}/sessions/", {"is_makeup": 1})
        self.assertEqual(teacher_view.data["count"], 0)  # rattrapage confie a un autre enseignant

    def test_cancelled_session_exposes_its_active_makeup(self):
        self.assertIsNone(self.as_user(self.n1).get(f"{API}/sessions/{self.original}/").data["active_makeup_id"])
        makeup = self.request_makeup().data["id"]
        week = self.as_user(self.n1).get(f"{API}/timetable/week/", {"date": self.monday.isoformat()}).data
        original = next(item for day in week["days"] for item in day["sessions"] if item["id"] == self.original)
        self.assertEqual(original["active_makeup_id"], makeup)
