"""Gestion des seances : creation, validation, modification, suppression, annulation."""
from __future__ import annotations

from datetime import timedelta

from audit.models import AuditEvent
from notifications.models import Notification
from schedule.models import ScheduleSession

from .base import API, ScheduleTestCase


class SessionCreationTests(ScheduleTestCase):
    def test_valid_creation_derives_context_from_p1_module(self):
        response = self.create()
        self.assertEqual(response.data["count"], 1)
        item = response.data["results"][0]
        self.assertEqual(item["status"], "DRAFT")
        self.assertEqual(item["program"], self.program.pk)
        self.assertEqual(item["semester"], self.semester.pk)
        self.assertEqual(item["academic_year"], self.year.pk)
        self.assertEqual(item["level"], 1)
        self.assertEqual(item["start_time"], "08:00")
        # Contrat de la feuille de presence P3.
        self.assertEqual(item["slot"], "08:00-09:30")
        self.assertEqual(item["session_date"], self.monday.isoformat())
        self.assertTrue(AuditEvent.objects.filter(action="schedule.session_created").exists())

    def test_level_follows_semester_number(self):
        item = self.create(module=self.module_l2.pk, date=self.monday.isoformat()).data["results"][0]
        self.assertEqual(item["level"], 2)

    def test_subgroup_label_is_part_of_p3_slot(self):
        item = self.create(group_label="G1", session_type="TD").data["results"][0]
        self.assertEqual(item["slot"], "08:00-09:30 G1")

    def test_end_before_start_is_rejected(self):
        self.create(expect=400, start_time="10:00", end_time="09:00")
        self.create(expect=400, start_time="10:00", end_time="10:00")

    def test_date_outside_semester_is_rejected(self):
        far = self.semester.end_date + timedelta(days=3)
        response = self.create(expect=400, date=far.isoformat())
        self.assertIn("date", response.data["error"]["details"])

    def test_missing_and_invalid_references_are_rejected(self):
        payload = self.payload()
        del payload["room"]
        response = self.as_user(self.n1).post(f"{API}/sessions/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.create(expect=400, module=999999)
        self.create(expect=400, teacher=999999)
        self.create(expect=400, session_type="XX")
        self.create(expect=400, group_label="G 1; DROP")
        self.create(expect=400, date="2026-13-45")

    def test_teacher_must_be_assigned_to_the_module(self):
        response = self.create(expect=400, teacher=self.teacher2.pk, module=self.module_l2.pk)
        self.assertIn("teacher", response.data["error"]["details"])

    def test_inactive_room_and_module_are_rejected(self):
        self.room2.is_active = False
        self.room2.save()
        self.create(expect=400, room=self.room2.pk)
        self.module_bd.is_active = False
        self.module_bd.save()
        self.create(expect=400, module=self.module_bd.pk)

    def test_weekly_series_creates_one_session_per_week(self):
        until = self.monday + timedelta(weeks=3)
        response = self.create(repeat_until=until.isoformat())
        self.assertEqual(response.data["count"], 4)
        series = {item["series_id"] for item in response.data["results"]}
        self.assertEqual(len(series), 1)
        self.assertEqual(
            [item["date"] for item in response.data["results"]],
            [(self.monday + timedelta(weeks=k)).isoformat() for k in range(4)],
        )

    def test_series_with_one_conflicting_week_creates_nothing(self):
        self.create(date=(self.monday + timedelta(weeks=2)).isoformat(), module=self.module_bd.pk)
        response = self.create(expect=409, repeat_until=(self.monday + timedelta(weeks=3)).isoformat())
        self.assertEqual(response.data["error"]["code"], "conflict")
        self.assertEqual(ScheduleSession.objects.filter(module=self.module).count(), 0)

    def test_series_end_before_start_is_rejected(self):
        self.create(expect=400, repeat_until=(self.monday - timedelta(days=1)).isoformat())


class SessionPermissionTests(ScheduleTestCase):
    def test_only_scoped_administrators_create_sessions(self):
        for user in (self.student1, self.teacher, self.support):
            self.create(user=user, expect=403)
        self.create(user=self.n1_math, expect=403)  # autre departement
        # Doyen (N2) : lecture seule, aucune creation de cours.
        self.create(user=self.n2, expect=403, start_time="10:00", end_time="11:00")
        self.create(user=self.n3, start_time="13:00", end_time="14:30")

    def test_anonymous_is_rejected(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f"{API}/sessions/").status_code, 401)
        self.assertEqual(self.client.post(f"{API}/sessions/", self.payload(), format="json").status_code, 401)

    def test_out_of_scope_administrator_cannot_touch_session(self):
        session_id = self.create_id()
        client = self.as_user(self.n1_math)
        self.assertEqual(client.get(f"{API}/sessions/{session_id}/").status_code, 404)
        self.assertEqual(client.patch(f"{API}/sessions/{session_id}/", {"notes": "x"}, format="json").status_code, 404)
        self.assertEqual(client.delete(f"{API}/sessions/{session_id}/").status_code, 404)


class SessionUpdateDeleteTests(ScheduleTestCase):
    def test_draft_update(self):
        session_id = self.create_id()
        response = self.as_user(self.n1).patch(
            f"{API}/sessions/{session_id}/",
            {"room": self.room2.pk, "start_time": "10:00", "end_time": "12:00", "session_type": "TD"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual((response.data["room"], response.data["start_time"], response.data["session_type"]),
                         (self.room2.pk, "10:00", "TD"))
        self.assertEqual(response.data["revision"], 1)

    def test_update_rejects_invalid_range(self):
        session_id = self.create_id()
        response = self.as_user(self.n1).patch(f"{API}/sessions/{session_id}/", {"end_time": "07:00"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_delete_draft(self):
        session_id = self.create_id()
        self.assertEqual(self.as_user(self.n1).delete(f"{API}/sessions/{session_id}/").status_code, 204)
        self.assertFalse(ScheduleSession.objects.filter(pk=session_id).exists())

    def test_published_session_cannot_be_deleted(self):
        session_id = self.published_id()
        response = self.as_user(self.n3).delete(f"{API}/sessions/{session_id}/")
        self.assertEqual(response.status_code, 409)

    def test_cancel_published_session_requires_reason_and_notifies(self):
        session_id = self.published_id()
        Notification.objects.all().delete()
        client = self.as_user(self.n1)
        self.assertEqual(client.post(f"{API}/sessions/{session_id}/cancel/", {}, format="json").status_code, 400)
        response = client.post(f"{API}/sessions/{session_id}/cancel/", {"reason": "Enseignant malade"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "CANCELLED")
        recipients = set(Notification.objects.filter(title="Seance annulee").values_list("recipient_id", flat=True))
        self.assertEqual(recipients, {self.teacher.pk, self.student1.pk, self.student2.pk})
        # Une seconde annulation est refusee (aucune double notification).
        self.assertEqual(
            client.post(f"{API}/sessions/{session_id}/cancel/", {"reason": "bis"}, format="json").status_code, 409
        )
        self.assertEqual(Notification.objects.filter(title="Seance annulee").count(), 3)

    def test_draft_cannot_be_cancelled(self):
        session_id = self.create_id()
        response = self.as_user(self.n1).post(f"{API}/sessions/{session_id}/cancel/", {"reason": "x"}, format="json")
        self.assertEqual(response.status_code, 409)

    def test_cancelled_session_frees_the_slot(self):
        session_id = self.published_id()
        self.as_user(self.n1).post(f"{API}/sessions/{session_id}/cancel/", {"reason": "Greve"}, format="json")
        self.create(module=self.module_bd.pk)  # meme enseignant, salle, groupe, horaire
