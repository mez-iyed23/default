"""Detection des conflits enseignant / salle / groupe (409)."""
from __future__ import annotations

from datetime import timedelta

from schedule.models import ScheduleSession

from .base import API, ScheduleTestCase


class ConflictTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.create()  # 08:00-09:30, teacher, A101, GL niveau 1

    def conflict(self, **overrides):
        response = self.create(expect=409, **overrides)
        self.assertEqual(response.data["error"]["code"], "conflict")
        return response.data["error"]["details"]["conflicts"][0]["types"]

    def test_same_teacher_same_time(self):
        types = self.conflict(module=self.module_l2.pk, room=self.room2.pk)
        self.assertEqual(types, ["teacher"])

    def test_same_room(self):
        types = self.conflict(module=self.module_l2.pk, teacher=self.teacher3.pk)
        self.assertNotIn("teacher", types)
        self.assertIn("room", types)

    def test_same_group(self):
        types = self.conflict(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk)
        self.assertEqual(types, ["group"])

    def test_message_explains_the_conflict(self):
        response = self.create(expect=409, module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk)
        message = response.data["error"]["message"]
        self.assertIn("groupe", message)
        self.assertIn("Algorithmique", message)
        self.assertIn("08:00", message)

    def test_partial_overlap(self):
        self.conflict(module=self.module_bd.pk, start_time="09:00", end_time="10:30")
        self.conflict(module=self.module_bd.pk, start_time="07:00", end_time="08:30")

    def test_contained_and_containing(self):
        self.conflict(module=self.module_bd.pk, start_time="08:30", end_time="09:00")
        self.conflict(module=self.module_bd.pk, start_time="07:00", end_time="11:00")

    def test_adjacent_sessions_do_not_conflict(self):
        self.create(module=self.module_bd.pk, start_time="09:30", end_time="11:00")
        self.create(module=self.module_bd.pk, start_time="06:30", end_time="08:00")

    def test_other_resources_or_other_day_do_not_conflict(self):
        # Meme jour et meme horaire : autre promotion (niveau 2), autre enseignant, autre salle.
        self.create(module=self.module_l2.pk, teacher=self.teacher3.pk, room=self.room2.pk)
        # Memes ressources le lendemain.
        self.create(module=self.module_bd.pk, date=(self.monday + timedelta(days=1)).isoformat())

    def test_subgroups(self):
        # Deux sous-groupes en parallele : pas de conflit entre eux...
        self.create(module=self.module_bd.pk, group_label="G1", start_time="10:00", end_time="11:00")
        self.create(
            module=self.module_bd.pk, group_label="G2", teacher=self.teacher2.pk, room=self.room2.pk,
            start_time="10:00", end_time="11:00",
        )
        # ...mais la promotion entiere est en conflit avec un sous-groupe.
        self.conflict(module=self.module.pk, teacher=self.teacher2.pk, room=self.amphi.pk,
                      start_time="10:30", end_time="11:30")
        self.conflict(module=self.module.pk, teacher=self.teacher2.pk, room=self.amphi.pk,
                      group_label="G1", start_time="08:00", end_time="09:00")

    def test_update_into_conflict_is_rejected(self):
        other = self.create_id(module=self.module_bd.pk, start_time="10:00", end_time="11:00")
        response = self.as_user(self.n1).patch(f"{API}/sessions/{other}/", {"start_time": "09:00"}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ScheduleSession.objects.get(pk=other).start_time.strftime("%H:%M"), "10:00")

    def test_update_does_not_conflict_with_itself(self):
        session_id = ScheduleSession.objects.get().pk
        response = self.as_user(self.n1).patch(
            f"{API}/sessions/{session_id}/", {"end_time": "10:00"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)

    def test_conflict_check_endpoint_saves_nothing(self):
        response = self.as_user(self.n1).post(
            f"{API}/sessions/conflicts/", self.payload(module=self.module_bd.pk, start_time="09:00"), format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["has_conflicts"])
        free = self.as_user(self.n1).post(
            f"{API}/sessions/conflicts/", self.payload(module=self.module_bd.pk, start_time="09:30", end_time="10:00"),
            format="json",
        )
        self.assertFalse(free.data["has_conflicts"])
        self.assertEqual(ScheduleSession.objects.count(), 1)
        self.assertEqual(
            self.as_user(self.student1).post(f"{API}/sessions/conflicts/", self.payload(), format="json").status_code,
            403,
        )
