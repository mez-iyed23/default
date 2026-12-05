"""Salles et disponibilite (R13)."""
from __future__ import annotations

from schedule.models import Room

from .base import API, ScheduleTestCase


class RoomAvailabilityTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.session_id = self.create_id()  # A101 08:00-09:30

    def check(self, user=None, **params):
        query = {"date": self.monday.isoformat(), "start_time": "09:00", "end_time": "10:00", **params}
        return self.as_user(user or self.n1).get(f"{API}/rooms/availability/", query)

    def test_busy_room_explains_the_conflict(self):
        response = self.check(room=self.room.pk)
        self.assertEqual(response.status_code, 200)
        result = response.data["results"][0]
        self.assertFalse(result["available"])
        self.assertEqual(result["conflicts"][0]["session_id"], self.session_id)

    def test_free_after_the_session_ends(self):
        response = self.check(room=self.room.pk, start_time="09:30", end_time="11:00")
        self.assertTrue(response.data["results"][0]["available"])

    def test_listing_all_rooms_with_capacity_filter(self):
        response = self.check()
        available = {item["room"]["code"]: item["available"] for item in response.data["results"]}
        self.assertEqual(available, {"A101": False, "AMPHI1": True, "B202": True})
        self.assertEqual(response.data["available_count"], 2)
        big = self.check(min_capacity=100)
        self.assertEqual([item["room"]["code"] for item in big.data["results"]], ["AMPHI1"])

    def test_cancelled_session_does_not_block(self):
        self.publish_all()
        self.as_user(self.n1).post(f"{API}/sessions/{self.session_id}/cancel/", {"reason": "Greve"}, format="json")
        self.assertTrue(self.check(room=self.room.pk).data["results"][0]["available"])

    def test_exclude_session_when_moving_it(self):
        response = self.check(room=self.room.pk, exclude_session=self.session_id)
        self.assertTrue(response.data["results"][0]["available"])

    def test_inactive_room_is_unavailable(self):
        Room.objects.filter(pk=self.room2.pk).update(is_active=False)
        result = self.check(room=self.room2.pk).data["results"][0]
        self.assertFalse(result["available"])
        self.assertEqual(result["reason"], "Salle desactivee.")

    def test_invalid_time_range(self):
        self.assertEqual(self.check(start_time="10:00", end_time="09:00").status_code, 400)
        self.assertEqual(self.check(start_time="", end_time="09:00").status_code, 400)

    def test_access(self):
        self.assertEqual(self.check(user=self.teacher).status_code, 200)
        self.assertEqual(self.check(user=self.student1).status_code, 403)


class RoomManagementTests(ScheduleTestCase):
    def test_room_crud_permissions(self):
        data = {"code": "C303", "name": "Salle C303", "capacity": 30, "kind": "LABO", "faculty": self.faculty.pk}
        self.assertEqual(self.as_user(self.n1).post(f"{API}/rooms/", data, format="json").status_code, 403)
        created = self.as_user(self.n2).post(f"{API}/rooms/", data, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        common = {**data, "code": "COMMON", "faculty": None}
        self.assertEqual(self.as_user(self.n2).post(f"{API}/rooms/", common, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.n3).post(f"{API}/rooms/", common, format="json").status_code, 201)
        patched = self.as_user(self.n2).patch(f"{API}/rooms/{created.data['id']}/", {"is_active": False}, format="json")
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(self.as_user(self.n2).post(f"{API}/rooms/", {**data, "capacity": 0}, format="json").status_code, 400)
        self.assertEqual(self.as_user(self.student1).get(f"{API}/rooms/").status_code, 200)
        # CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule a
        # l'attribution des salles (◎), comme a l'EDT (voir test_timetable.py).
        self.assertEqual(self.as_user(self.support).get(f"{API}/rooms/").status_code, 200)
        self.assertEqual(
            self.as_user(self.support).post(f"{API}/rooms/", {**data, "code": "C304"}, format="json").status_code,
            403,
        )
