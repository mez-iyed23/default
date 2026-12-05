"""Reservation directe de salle par un enseignant (sans validation N1)."""
from __future__ import annotations

from notifications.models import Notification

from schedule.models import RoomBooking, ScheduleSession

from .base import API, ScheduleTestCase


class RoomBookingTests(ScheduleTestCase):
    def booking_payload(self, **overrides):
        data = {
            "room": self.room.pk,
            "date": self.monday.isoformat(),
            "start_time": "10:00",
            "end_time": "11:30",
            "course_label": "TD Algorithmique - G2",
        }
        data.update(overrides)
        return data

    def book(self, user=None, expect=201, **overrides):
        response = self.as_user(user or self.teacher).post(
            f"{API}/room-bookings/", self.booking_payload(**overrides), format="json"
        )
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def test_teacher_books_room_directly_and_department_is_notified(self):
        response = self.book()
        self.assertEqual(response.data["status"], "CONFIRMED")
        self.assertEqual(response.data["room_code"], self.room.code)
        booking = RoomBooking.objects.get(pk=response.data["id"])
        self.assertEqual(booking.teacher, self.teacher)
        notification = Notification.objects.filter(
            recipient=self.n1, title="Nouvelle reservation de salle"
        ).first()
        self.assertIsNotNone(notification)
        self.assertIn(self.room.code, notification.message)
        self.assertIn("TD Algorithmique - G2", notification.message)
        self.assertIn("10:00", notification.message)

    def test_overlapping_booking_is_rejected_with_conflict_details(self):
        self.book()
        response = self.book(expect=409)
        details = response.data["error"]["details"]
        self.assertEqual(details["room"], self.room.code)
        self.assertEqual(details["conflicts"][0]["type"], "booking")
        self.assertEqual(RoomBooking.objects.count(), 1)

    def test_adjacent_booking_is_accepted(self):
        self.book()
        self.book(start_time="11:30", end_time="13:00")

    def test_booking_conflicts_with_a_timetable_session(self):
        self.create_id()  # 08:00-09:30 dans la salle A101
        response = self.book(start_time="09:00", end_time="10:15", expect=409)
        types = {item["type"] for item in response.data["error"]["details"]["conflicts"]}
        self.assertIn("session", types)

    def test_teacher_cannot_double_book_themselves(self):
        self.book(room=self.room.pk)
        response = self.book(room=self.room2.pk, expect=409)
        types = {item["type"] for item in response.data["error"]["details"]["conflicts"]}
        self.assertIn("teacher", types)

    def test_booking_marks_the_room_unavailable(self):
        self.book()
        response = self.as_user(self.n1).get(
            f"{API}/rooms/availability/",
            {
                "date": self.monday.isoformat(),
                "start_time": "10:15",
                "end_time": "11:00",
                "room": self.room.pk,
            },
        )
        self.assertEqual(response.status_code, 200, response.data)
        item = response.data["results"][0]
        self.assertFalse(item["available"])
        self.assertEqual(item["conflicts"][0]["types"], ["booking"])

    def test_student_and_dean_cannot_book(self):
        self.book(user=self.student1, expect=403)
        self.book(user=self.n2, expect=403)
        self.book(user=self.n1, expect=403)
        self.assertEqual(RoomBooking.objects.count(), 0)

    def test_booking_persists_and_is_listed_for_the_teacher(self):
        self.book()
        response = self.as_user(self.teacher).get(f"{API}/room-bookings/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        other = self.as_user(self.teacher2).get(f"{API}/room-bookings/")
        self.assertEqual(other.data["count"], 0)

    def test_maintenance_room_cannot_be_booked(self):
        self.room.maintenance_start = self.monday
        self.room.maintenance_end = self.monday
        self.room.maintenance_reason = "Travaux"
        self.room.save()
        self.book(expect=409)


class DeanReadOnlyTests(ScheduleTestCase):
    def test_dean_cannot_create_a_regular_course(self):
        self.create(user=self.n2, expect=403)
        self.assertEqual(ScheduleSession.objects.count(), 0)

    def test_dean_cannot_edit_or_delete_a_session(self):
        session_id = self.create_id()
        patched = self.as_user(self.n2).patch(
            f"{API}/sessions/{session_id}/", {"notes": "modification"}, format="json"
        )
        self.assertEqual(patched.status_code, 403)
        deleted = self.as_user(self.n2).delete(f"{API}/sessions/{session_id}/")
        self.assertEqual(deleted.status_code, 403)
        self.assertTrue(ScheduleSession.objects.filter(pk=session_id).exists())

    def test_dean_can_still_view_the_timetable(self):
        self.create_id()
        response = self.as_user(self.n2).get(f"{API}/sessions/")
        self.assertEqual(response.status_code, 200)
