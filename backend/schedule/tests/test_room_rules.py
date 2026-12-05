"""CDC M1 : affectation des salles (RG-05), capacite / type (RG-07), pause,
avertissements non bloquants (RG-08), solutions de resolution et rapport.
"""
from __future__ import annotations

from datetime import time, timedelta

from schedule.models import Room, ScheduleSession

from .base import API, ScheduleTestCase


class RoomAllocationTests(ScheduleTestCase):
    def allocate(self, room, department):
        # La gestion du parc est reservee a N3 ; le doyen (N2) est en lecture seule.
        response = self.as_user(self.n3).patch(f"{API}/rooms/{room.pk}/", {"department": department.pk}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response

    def test_n3_allocates_a_room_to_a_department(self):
        data = self.allocate(self.room2, self.department).data
        self.assertEqual(data["department"], self.department.pk)
        self.assertEqual(data["department_code"], "INFO")

    def test_department_must_belong_to_the_room_faculty(self):
        other_faculty_department = self.other_department
        response = self.as_user(self.n3).patch(
            f"{API}/rooms/{self.amphi.pk}/", {"department": other_faculty_department.pk}, format="json"
        )
        # L'amphi n'a pas de faculte gestionnaire : l'affectation est refusee.
        self.assertEqual(response.status_code, 400, response.data)

    def test_n1_can_only_book_rooms_of_their_department(self):
        self.allocate(self.room2, self.other_department)
        response = self.create(expect=400, room=self.room2.pk, session_type="TD")
        self.assertIn("affectee au departement", response.data["error"]["details"]["room"][0])
        self.assertFalse(ScheduleSession.objects.exists())

    def test_common_room_stays_usable_by_every_department(self):
        self.create(room=self.room2.pk, session_type="TD")  # departement vide = commune
        self.assertEqual(ScheduleSession.objects.count(), 1)

    def test_room_list_can_be_filtered_by_department(self):
        self.allocate(self.room2, self.other_department)
        codes = [item["code"] for item in self.as_user(self.n1).get(f"{API}/rooms/", {"department": self.department.pk}).data["results"]]
        self.assertIn("A101", codes)
        self.assertNotIn("B202", codes)


class RoomTypeAndCapacityTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.td_room = Room.objects.create(code="TD1", name="Salle TD 1", capacity=30, kind="SALLE", faculty=self.faculty)
        self.labo = Room.objects.create(code="LABO1", name="Labo 1", capacity=20, kind="LABO", faculty=self.faculty)

    def test_cm_requires_an_amphitheatre(self):
        response = self.create(expect=400, room=self.td_room.pk)
        self.assertIn("exige une salle de type", response.data["error"]["details"]["room"][0])

    def test_tp_requires_a_lab(self):
        self.create(expect=400, session_type="TP", room=self.td_room.pk)
        self.create(session_type="TP", room=self.labo.pk)

    def test_td_accepts_a_td_room(self):
        self.create(session_type="TD", room=self.td_room.pk)

    def test_capacity_is_blocking(self):
        small = Room.objects.create(code="PETIT", name="Petit amphi", capacity=1, kind="AMPHI", faculty=self.faculty)
        response = self.create(expect=400, room=small.pk)  # 2 etudiants inscrits
        self.assertIn("capacite insuffisante", response.data["error"]["details"]["room"][0])

    def test_subgroup_capacity_is_not_guessable(self):
        small = Room.objects.create(code="PETIT", name="Petit amphi", capacity=1, kind="AMPHI", faculty=self.faculty)
        self.create(room=small.pk, session_type="TD", group_label="G1")

    def test_lunch_break_cannot_be_crossed(self):
        response = self.create(expect=400, start_time="12:00", end_time="13:30")
        self.assertIn("pause dejeuner", response.data["error"]["details"]["start_time"][0])


class WarningTests(ScheduleTestCase):
    def check(self, **overrides):
        response = self.as_user(self.n1).post(f"{API}/sessions/conflicts/", self.payload(**overrides), format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_teacher_daily_load_warns_without_blocking(self):
        self.create()  # 08:00-09:30
        self.create(module=self.module_bd.pk, room=self.room2.pk, start_time="09:40", end_time="11:10")
        self.create(module=self.module_l2.pk, room=self.amphi.pk, start_time="11:20", end_time="12:50")
        self.create(start_time="13:00", end_time="14:30")
        data = self.check(start_time="14:40", end_time="16:10")
        self.assertFalse(data["has_conflicts"])
        codes = [item["code"] for item in data["warnings"]]
        self.assertIn("TEACHER_DAILY_LOAD", codes)

    def test_group_daily_load_warns_without_blocking(self):
        plan = [
            ("08:00", "09:30", self.module, self.teacher, self.room),
            ("09:40", "11:10", self.module_bd, self.teacher2, self.room2),
            ("11:20", "12:50", self.module, self.teacher, self.room),
            ("13:00", "14:30", self.module_bd, self.teacher2, self.room2),
            ("14:40", "16:10", self.module, self.teacher, self.room),
        ]
        for start, end, module, teacher, room in plan:
            self.create(module=module.pk, teacher=teacher.pk, room=room.pk, start_time=start, end_time=end)
        data = self.check(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk,
                          start_time="16:20", end_time="17:50")
        self.assertFalse(data["has_conflicts"])
        codes = [item["code"] for item in data["warnings"]]
        self.assertIn("GROUP_DAILY_LOAD", codes)
        self.assertNotIn("TEACHER_DAILY_LOAD", codes)

    def test_no_warning_below_the_limits(self):
        self.create()
        data = self.check(module=self.module_bd.pk, start_time="09:40", end_time="11:10")
        self.assertEqual(data["warnings"], [])


class ResolutionTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.create()  # 08:00-09:30, teacher, A101, GL niveau 1

    def test_at_least_three_verified_suggestions(self):
        response = self.as_user(self.n1).post(
            f"{API}/sessions/conflicts/",
            self.payload(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk),
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["has_conflicts"])
        suggestions = response.data["suggestions"]
        self.assertGreaterEqual(len(suggestions), 3)
        self.assertTrue(all(item["reason"] for item in suggestions))
        self.assertEqual({item["kind"] for item in suggestions} >= {"slot"}, True)
        # Chaque proposition est re-verifiee : aucun conflit si on l'applique.
        for item in suggestions:
            body = self.payload(
                module=self.module_bd.pk,
                teacher=self.teacher2.pk,
                room=item["room_id"],
                date=item["date"],
                start_time=item["start_time"],
                end_time=item["end_time"],
            )
            again = self.as_user(self.n1).post(f"{API}/sessions/conflicts/", body, format="json")
            self.assertFalse(again.data["has_conflicts"], item)

    def test_no_suggestion_when_the_slot_is_free(self):
        response = self.as_user(self.n1).post(
            f"{API}/sessions/conflicts/", self.payload(module=self.module_bd.pk, start_time="09:40", end_time="11:10"),
            format="json",
        )
        self.assertFalse(response.data["has_conflicts"])
        self.assertEqual(response.data["suggestions"], [])


class ConflictReportTests(ScheduleTestCase):
    def report(self, user=None, **params):
        query = {"date_from": self.monday.isoformat(), "date_to": (self.monday + timedelta(days=4)).isoformat(), **params}
        return self.as_user(user or self.n1).get(f"{API}/conflicts/report/", query)

    def test_report_lists_overlapping_sessions(self):
        first = self.create_id()
        second = self.create_id(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk,
                                start_time="09:30", end_time="11:00")
        # Conflit introduit hors API (donnees heritees) : le rapport doit le voir.
        ScheduleSession.objects.filter(pk=second).update(start_time=time(9, 0))
        data = self.report().data
        self.assertEqual(data["session_count"], 2)
        self.assertEqual(data["conflict_count"], 1)
        self.assertEqual(data["conflicts"][0]["types"], ["group"])
        self.assertEqual(
            {item["session_id"] for item in data["conflicts"][0]["sessions"]}, {first, second}
        )

    def test_report_is_empty_when_no_conflict(self):
        self.create_id()
        self.assertEqual(self.report().data["conflict_count"], 0)

    def test_report_requires_dates_and_admin(self):
        self.assertEqual(self.as_user(self.n1).get(f"{API}/conflicts/report/").status_code, 400)
        self.assertEqual(self.as_user(self.student1).get(f"{API}/conflicts/report/", {"date_from": "2026-01-01", "date_to": "2026-01-02"}).status_code, 403)
        self.assertEqual(self.as_user(self.teacher).get(f"{API}/conflicts/report/", {"date_from": "2026-01-01", "date_to": "2026-01-02"}).status_code, 403)