"""Vues d'emploi du temps et visibilite par role."""
from __future__ import annotations

from datetime import timedelta

from .base import API, ScheduleTestCase


class TimetableTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        tuesday = (self.monday + timedelta(days=1)).isoformat()
        self.s_late = self.create_id(start_time="14:00", end_time="15:30")
        self.s_early = self.create_id(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk)
        self.s_tue = self.create_id(date=tuesday)
        self.s_l2 = self.create_id(module=self.module_l2.pk, teacher=self.teacher3.pk, room=self.amphi.pk)
        self.s_next_week = self.create_id(date=(self.monday + timedelta(weeks=1)).isoformat())

    def week(self, user, **params):
        params.setdefault("date", self.monday.isoformat())
        response = self.as_user(user).get(f"{API}/timetable/week/", params)
        self.assertEqual(response.status_code, 200, getattr(response, "data", None))
        return response.data

    @staticmethod
    def ids(week):
        return [item["id"] for day in week["days"] for item in day["sessions"]]

    def test_weekly_view_is_grouped_by_day_and_ordered(self):
        week = self.week(self.n1, date=(self.monday + timedelta(days=3)).isoformat())
        sunday = self.monday - timedelta(days=1)
        self.assertEqual(week["week_start"], sunday.isoformat())
        self.assertEqual(week["week_end"], (sunday + timedelta(days=4)).isoformat())
        self.assertEqual(len(week["days"]), 5)  # dimanche -> jeudi (CDC M1)
        self.assertEqual([day["weekday"] for day in week["days"]], [7, 1, 2, 3, 4])
        self.assertEqual(week["days"][0]["sessions"], [])  # dimanche libre
        monday_ids = [item["id"] for item in week["days"][1]["sessions"]]
        self.assertEqual(monday_ids[-1], self.s_late)  # 14:00 apres les seances de 08:00
        self.assertEqual([item["id"] for item in week["days"][2]["sessions"]], [self.s_tue])
        self.assertNotIn(self.s_next_week, self.ids(week))

    def test_semester_view_groups_by_week(self):
        response = self.as_user(self.n1).get(f"{API}/timetable/semester/", {"semester": self.semester.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 4)  # la seance de niveau 2 est au semestre 3
        self.assertEqual(len(response.data["weeks"]), 2)
        self.assertFalse(response.data["semester"]["published"])
        self.assertEqual(self.as_user(self.n1).get(f"{API}/timetable/semester/").status_code, 400)

    def test_filters_teacher_group_room_module(self):
        self.assertEqual(sorted(self.ids(self.week(self.n1, teacher=self.teacher2.pk))), [self.s_early])
        self.assertEqual(sorted(self.ids(self.week(self.n1, room=self.amphi.pk))), [self.s_l2])
        self.assertEqual(sorted(self.ids(self.week(self.n1, module=self.module_bd.pk))), [self.s_early])
        group = self.ids(self.week(self.n1, program=self.program.pk, level=2))
        self.assertEqual(group, [self.s_l2])

    def test_invalid_filters_are_400(self):
        for params in ({"teacher": "abc"}, {"date": "2026-02-31"}, {"level": "-1"}, {"status": "NOPE"},
                       {"teacher": "99999999999"}):
            response = self.as_user(self.n1).get(f"{API}/timetable/week/", params)
            self.assertEqual(response.status_code, 400, params)

    def test_students_and_teachers_see_nothing_before_publication(self):
        self.assertEqual(self.ids(self.week(self.student1)), [])
        self.assertEqual(self.ids(self.week(self.teacher)), [])
        self.assertEqual(self.as_user(self.student1).get(f"{API}/sessions/{self.s_late}/").status_code, 404)

    def test_after_publication_each_role_sees_its_own_timetable(self):
        self.publish_all()
        self.publish_all(self.semester3)
        student = self.ids(self.week(self.student1))
        self.assertEqual(sorted(student), sorted([self.s_late, self.s_early, self.s_tue]))
        self.assertEqual(self.ids(self.week(self.student_l2)), [self.s_l2])
        self.assertEqual(self.ids(self.week(self.outsider)), [])
        teacher = self.ids(self.week(self.teacher2, mine=1))
        self.assertEqual(teacher, [self.s_early])
        # L'enseignant ne voit pas les seances des autres enseignants.
        self.assertEqual(self.as_user(self.teacher2).get(f"{API}/sessions/{self.s_late}/").status_code, 404)
        # Un etudiant ne peut pas lire la seance d'une autre promotion par identifiant.
        self.assertEqual(self.as_user(self.student1).get(f"{API}/sessions/{self.s_l2}/").status_code, 404)

    def test_administrative_scope(self):
        self.assertEqual(len(self.ids(self.week(self.n2))), 4)
        self.assertEqual(self.ids(self.week(self.n1_math)), [])
        overview = self.as_user(self.n1).get(f"{API}/timetable/overview/")
        self.assertEqual(overview.status_code, 200)
        first = next(row for row in overview.data["results"] if row["id"] == self.semester.pk)
        self.assertEqual(first["drafts"], 4)
        self.assertEqual(self.as_user(self.student1).get(f"{API}/timetable/overview/").status_code, 403)
        # CDC §3 : A3 (support ATS) a un acces lecture seule a l'EDT (matrice
        # RBAC : Emploi du temps et EMD = ◎ pour A3), sans perimetre restreint.
        self.assertEqual(self.as_user(self.support).get(f"{API}/timetable/week/").status_code, 200)
        self.assertEqual(self.as_user(self.support).get(f"{API}/timetable/overview/").status_code, 403)

    def test_list_endpoint_is_paginated_and_filterable_by_dates(self):
        response = self.as_user(self.n1).get(
            f"{API}/sessions/", {"date_from": self.monday.isoformat(), "date_to": self.monday.isoformat()}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)
        bad = self.as_user(self.n1).get(
            f"{API}/sessions/", {"date_from": self.monday.isoformat(), "date_to": "2000-01-01"}
        )
        self.assertEqual(bad.status_code, 400)


class TimetableIcsTests(ScheduleTestCase):
    """Export iCalendar : seances diffusees uniquement, perimetre de l'utilisateur."""

    def setUp(self):
        super().setUp()
        self.published = self.create_id(notes="Apporter: cours; TD, exercices")
        self.cancelled = self.create_id(start_time="10:00", end_time="11:30")
        self.l2 = self.create_id(module=self.module_l2.pk, teacher=self.teacher3.pk, room=self.amphi.pk)
        self.publish_all()
        self.publish_all(self.semester3)
        self.as_user(self.n1).post(f"{API}/sessions/{self.cancelled}/cancel/", {"reason": "Greve"}, format="json")
        self.draft = self.create_id(start_time="16:00", end_time="17:30")

    def ics(self, user, expect=200, **params):
        response = self.as_user(user).get(f"{API}/timetable/ics/", params, HTTP_ACCEPT="text/calendar")
        self.assertEqual(response.status_code, expect)
        return response.content.decode("utf-8") if expect == 200 else response

    def test_student_export_contains_only_broadcast_sessions_of_the_cohort(self):
        body = self.ics(self.student1)
        self.assertTrue(body.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertIn(f"UID:session-{self.published}@", body)
        self.assertIn(f"UID:session-{self.cancelled}@", body)
        self.assertNotIn(f"UID:session-{self.draft}@", body)
        self.assertNotIn(f"UID:session-{self.l2}@", body)
        self.assertEqual(body.count("BEGIN:VEVENT"), 2)
        self.assertIn("STATUS:CANCELLED", body)
        self.assertIn(f"DTSTART:{self.monday:%Y%m%d}T080000\r\n", body)  # heure murale, sans decalage
        self.assertIn(r"Apporter: cours\; TD\, exercices", body.replace("\r\n ", ""))
        self.assertTrue(all(len(line.encode()) <= 75 for line in body.split("\r\n")))

    def test_admin_export_never_contains_drafts_and_respects_filters(self):
        body = self.ics(self.n1)
        self.assertNotIn(f"UID:session-{self.draft}@", body)
        self.assertEqual(body.count("BEGIN:VEVENT"), 3)
        only_l1 = self.ics(self.n1, semester=self.semester.pk)
        self.assertNotIn(f"UID:session-{self.l2}@", only_l1)
        self.assertIn('filename="emploi-du-temps.ics"', self.client.get(f"{API}/timetable/ics/")["Content-Disposition"])

    def test_teacher_mine_export(self):
        body = self.ics(self.teacher3, mine=1)
        self.assertEqual(body.count("BEGIN:VEVENT"), 1)
        self.assertIn(f"UID:session-{self.l2}@", body)

    def test_export_access_control(self):
        # A3 lit l'EDT (voir test_administrative_scope) : l'export .ics, une
        # autre vue des memes seances diffusees, lui est donc ouvert aussi.
        self.ics(self.support, expect=200)
        self.client.force_authenticate(None)
        self.assertIn(self.client.get(f"{API}/timetable/ics/").status_code, (401, 403))
        self.ics(self.n1, expect=400, date_from="pas-une-date")
