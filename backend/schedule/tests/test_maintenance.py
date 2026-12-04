"""Maintenance des salles (R13) : reservations refusees (409), etat de salle protege.

Regles :

* une salle en maintenance un jour donne ne peut pas etre reservee ce jour-la
  (creation, serie hebdomadaire tout-ou-rien, deplacement, rattrapage) ;
* une salle ne peut pas etre desactivee ni mise en maintenance tant que des
  seances a venir l'occupent sur la periode (409, seances listees) ;
* la disponibilite (``rooms/availability``) explique l'indisponibilite.
"""
from __future__ import annotations

from datetime import timedelta

from schedule.models import Room, ScheduleSession

from .base import API, ScheduleTestCase


class RoomMaintenanceTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.next_week = self.monday + timedelta(weeks=1)

    def set_maintenance(self, room, start, end=None, reason="Travaux"):
        Room.objects.filter(pk=room.pk).update(maintenance_start=start, maintenance_end=end, maintenance_reason=reason)

    def patch_room(self, user, room, expect, **fields):
        response = self.as_user(user).patch(f"{API}/rooms/{room.pk}/", fields, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    # ------------------------------------------------------------------ reservations
    def test_booking_a_room_under_maintenance_is_refused_with_409(self):
        self.set_maintenance(self.room, self.monday, self.monday)
        response = self.create(expect=409)
        error = response.data["error"]
        self.assertIn("maintenance", error["message"])
        self.assertEqual(error["details"]["dates"], [self.monday.isoformat()])
        self.assertEqual(error["details"]["maintenance"]["reason"], "Travaux")
        self.assertFalse(ScheduleSession.objects.exists())

    def test_room_is_bookable_outside_the_maintenance_period(self):
        self.set_maintenance(self.room, self.monday + timedelta(days=1), self.monday + timedelta(days=3))
        self.create()  # lundi : avant la maintenance
        self.create(date=(self.monday + timedelta(days=4)).isoformat())  # vendredi : apres

    def test_open_ended_maintenance_blocks_every_later_date(self):
        self.set_maintenance(self.room, self.monday)
        self.create(expect=409, date=(self.monday + timedelta(weeks=3)).isoformat())

    def test_weekly_series_is_all_or_nothing(self):
        self.set_maintenance(self.room, self.next_week, self.next_week)
        response = self.create(expect=409, repeat_until=(self.monday + timedelta(weeks=3)).isoformat())
        self.assertEqual(response.data["error"]["details"]["dates"], [self.next_week.isoformat()])
        self.assertEqual(ScheduleSession.objects.count(), 0)  # aucune occurrence creee

    def test_moving_a_session_into_maintenance_is_refused(self):
        session_id = self.create_id()
        self.set_maintenance(self.room2, self.monday, self.monday)
        response = self.as_user(self.n1).patch(f"{API}/sessions/{session_id}/", {"room": self.room2.pk}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ScheduleSession.objects.get(pk=session_id).room_id, self.room.pk)

    def test_editing_notes_of_an_existing_session_is_not_blocked(self):
        session_id = self.create_id()
        # Maintenance posee hors API (donnees heritees) : la seance existante reste editable.
        self.set_maintenance(self.room, self.monday, self.monday)
        response = self.as_user(self.n1).patch(f"{API}/sessions/{session_id}/", {"notes": "Apporter le projecteur"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)

    def test_makeup_in_a_room_under_maintenance_is_refused(self):
        session_id = self.published_id()
        self.as_user(self.n1).post(f"{API}/sessions/{session_id}/cancel/", {"reason": "Greve"}, format="json")
        self.set_maintenance(self.room, self.next_week, self.next_week)
        body = {"date": self.next_week.isoformat(), "start_time": "10:00", "end_time": "11:30", "reason": "Rattrapage"}
        response = self.as_user(self.n1).post(f"{API}/sessions/{session_id}/makeup/", body, format="json")
        self.assertEqual(response.status_code, 409, response.data)
        self.assertFalse(ScheduleSession.objects.filter(is_makeup=True).exists())

    def test_requested_makeup_cannot_be_approved_once_the_room_is_under_maintenance(self):
        session_id = self.published_id()
        self.as_user(self.n1).post(f"{API}/sessions/{session_id}/cancel/", {"reason": "Greve"}, format="json")
        body = {"date": self.next_week.isoformat(), "start_time": "10:00", "end_time": "11:30", "reason": "Rattrapage"}
        request = self.as_user(self.teacher).post(f"{API}/sessions/{session_id}/makeup/", body, format="json")
        self.assertEqual(request.status_code, 201, request.data)
        # Une demande en attente ne bloque pas la salle : la maintenance est acceptee...
        self.patch_room(self.n2, self.room, 200, maintenance_start=self.next_week.isoformat(),
                        maintenance_end=self.next_week.isoformat())
        # ... et la validation de la demande est alors refusee.
        decision = self.as_user(self.n1).post(f"{API}/sessions/{request.data['id']}/makeup-decision/", {"action": "APPROVE"}, format="json")
        self.assertEqual(decision.status_code, 409, decision.data)
        self.assertEqual(ScheduleSession.objects.get(pk=request.data["id"]).status, "REQUESTED")

    # ------------------------------------------------------------------ etat de la salle
    def test_maintenance_over_booked_sessions_is_refused_and_lists_them(self):
        session_id = self.create_id()
        response = self.patch_room(self.n2, self.room, 409, maintenance_start=self.monday.isoformat(),
                                   maintenance_reason="Degat des eaux")
        self.assertEqual([item["id"] for item in response.data["error"]["details"]["sessions"]], [session_id])
        self.assertIsNone(Room.objects.get(pk=self.room.pk).maintenance_start)

    def test_maintenance_on_a_free_period_is_accepted_and_exposed(self):
        self.create_id()  # lundi
        response = self.patch_room(self.n2, self.room, 200, maintenance_start=self.next_week.isoformat(),
                                   maintenance_end=(self.next_week + timedelta(days=4)).isoformat(),
                                   maintenance_reason="Peinture")
        self.assertEqual(response.data["maintenance_reason"], "Peinture")
        self.assertFalse(response.data["under_maintenance_today"])
        self.create(expect=409, date=self.next_week.isoformat())

    def test_deactivating_a_room_with_upcoming_sessions_is_refused(self):
        self.create_id()
        self.patch_room(self.n2, self.room, 409, is_active=False)
        self.assertTrue(Room.objects.get(pk=self.room.pk).is_active)
        self.patch_room(self.n2, self.room2, 200, is_active=False)  # salle libre

    def test_invalid_maintenance_periods_are_rejected(self):
        self.patch_room(self.n2, self.room, 400, maintenance_end=self.monday.isoformat())  # fin sans debut
        self.patch_room(self.n2, self.room, 400, maintenance_start=self.next_week.isoformat(),
                        maintenance_end=self.monday.isoformat())

    def test_only_room_managers_can_set_maintenance(self):
        for user in (self.n1, self.teacher, self.student1, self.support):
            self.patch_room(user, self.room, 403, maintenance_start=self.next_week.isoformat())
        self.assertIsNone(Room.objects.get(pk=self.room.pk).maintenance_start)

    def test_availability_explains_maintenance(self):
        self.set_maintenance(self.room, self.monday, self.monday, reason="Peinture")
        query = {"date": self.monday.isoformat(), "start_time": "14:00", "end_time": "15:00", "room": self.room.pk}
        result = self.as_user(self.n1).get(f"{API}/rooms/availability/", query).data["results"][0]
        self.assertFalse(result["available"])
        self.assertEqual(result["reason"], "Salle en maintenance : Peinture.")


class LegacyTimetableApiRemovedTests(ScheduleTestCase):
    def test_the_old_edt_api_is_no_longer_routed(self):
        for path in ("/api/v1/edt/seances/", "/api/v1/edt/notifications/",
                     "/api/v1/edt/mock/r13/salles/A101/disponibilite/"):
            self.assertEqual(self.as_user(self.n1).get(path).status_code, 404, path)
