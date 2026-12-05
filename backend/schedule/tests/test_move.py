"""Glisser-deposer de l'emploi du temps : le PATCH M1 reste l'unique autorite.

Couvre le deplacement (jour, heure, duree conservee), les conflits enseignant /
salle / groupe, les droits, les seances publiees (correction N2/N3 motivee), la
feuille de presence P3 et l'indication ``can_move`` exposee a l'interface.
"""
from __future__ import annotations

from datetime import timedelta

from academic_structure.models import Faculty
from notifications.models import Notification
from schedule.models import ScheduleSession

from .base import API, ScheduleTestCase
from .test_integration import p3_open


class SessionMoveTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.tuesday = (self.monday + timedelta(days=1)).isoformat()
        self.draft = self.create_id(group_label="G1")  # lundi 08:00-09:30, teacher, A101

    def move(self, user, session_id, expect, **fields):
        response = self.as_user(user).patch(f"{API}/sessions/{session_id}/", fields, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def week_item(self, user, session_id, day=None):
        week = self.as_user(user).get(f"{API}/timetable/week/", {"date": day or self.monday.isoformat()}).data
        return next(item for d in week["days"] for item in d["sessions"] if item["id"] == session_id)

    def conflict_types(self, response):
        return sorted({t for c in response.data["error"]["details"]["conflicts"] for t in c["types"]})

    # ------------------------------------------------------------------ succes
    def test_draft_moved_to_another_day_and_time_keeps_its_duration(self):
        response = self.move(self.n1, self.draft, 200, date=self.tuesday, start_time="10:30", end_time="12:00")
        self.assertEqual((response.data["date"], response.data["start_time"], response.data["end_time"]),
                         (self.tuesday, "10:30", "12:00"))
        self.assertTrue(response.data["can_move"]["allowed"])
        session = ScheduleSession.objects.get(pk=self.draft)
        self.assertEqual(session.revision, 1)
        self.assertEqual(Notification.objects.filter(category="academique").count(), 0)  # brouillon : silence

    def test_move_within_the_same_day(self):
        self.move(self.n1, self.draft, 200, start_time="14:00", end_time="15:30")
        self.assertEqual(str(ScheduleSession.objects.get(pk=self.draft).start_time), "14:00:00")

    def test_conflict_precheck_ignores_the_moved_session_itself(self):
        body = {"module": self.module.pk, "teacher": self.teacher.pk, "room": self.room.pk, "group_label": "G1",
                "date": self.monday.isoformat(), "start_time": "08:30", "end_time": "10:00",
                "exclude_session": self.draft}
        response = self.as_user(self.n1).post(f"{API}/sessions/conflicts/", body, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["has_conflicts"])

    # ------------------------------------------------------------------ conflits
    def test_teacher_conflict_rejects_the_move(self):
        self.create_id(module=self.module_bd.pk, room=self.room2.pk, group_label="G2", date=self.tuesday)
        response = self.move(self.n1, self.draft, 409, date=self.tuesday)
        self.assertEqual(self.conflict_types(response), ["teacher"])
        self.assertEqual(ScheduleSession.objects.get(pk=self.draft).date, self.monday)  # inchangee

    def test_room_conflict_rejects_the_move(self):
        self.create_id(module=self.module_bd.pk, teacher=self.teacher2.pk, group_label="G2",
                       start_time="10:00", end_time="11:30")
        response = self.move(self.n1, self.draft, 409, start_time="11:00", end_time="12:30")
        self.assertEqual(self.conflict_types(response), ["room"])

    def test_group_conflict_rejects_the_move(self):
        self.create_id(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk,
                       start_time="10:00", end_time="11:30")  # promotion entiere
        response = self.move(self.n1, self.draft, 409, start_time="10:30", end_time="12:00")
        self.assertEqual(self.conflict_types(response), ["group"])

    def test_adjacent_slot_is_accepted(self):
        self.create_id(module=self.module_bd.pk, start_time="10:00", end_time="11:30")
        self.move(self.n1, self.draft, 200, start_time="08:30", end_time="10:00")

    # ------------------------------------------------------------------ droits
    def test_users_without_write_rights_cannot_move(self):
        self.move(self.student1, self.draft, 403, start_time="10:00", end_time="11:30")
        self.move(self.teacher, self.draft, 403, start_time="10:00", end_time="11:30")
        self.move(self.support, self.draft, 403, start_time="10:00", end_time="11:30")
        self.move(self.n1_math, self.draft, 404, start_time="10:00", end_time="11:30")  # hors perimetre
        foreign_n2 = self.user("N2FLE", "N2", "Autre", faculty=Faculty.objects.create(code="FLE", name="Lettres"))
        self.move(foreign_n2, self.draft, 403, start_time="10:00", end_time="11:30")  # doyen lecture seule
        self.assertEqual(str(ScheduleSession.objects.get(pk=self.draft).start_time), "08:00:00")

    def test_can_move_hint_for_each_role(self):
        self.assertEqual(self.week_item(self.n1, self.draft)["can_move"],
                         {"allowed": True, "requires_reason": False, "reason": ""})
        self.publish_all()
        # CDC §3 : N1 publie et corrige son EDT (motif obligatoire).
        n1_view = self.week_item(self.n1, self.draft)["can_move"]
        self.assertTrue(n1_view["allowed"])
        self.assertTrue(n1_view["requires_reason"])
        # Doyen (N2) : consultation seule, aucune correction d'EDT.
        self.assertEqual(self.week_item(self.n2, self.draft)["can_move"],
                         {"allowed": False, "requires_reason": False, "reason": "Consultation seule."})
        for reader in (self.teacher, self.student1):
            hint = self.week_item(reader, self.draft)["can_move"]
            self.assertEqual((hint["allowed"], hint["reason"]), (False, "Consultation seule."))

    def test_session_under_publication_review_is_not_movable(self):
        self.as_user(self.n1).post(f"{API}/publications/", {"semester": self.semester.pk}, format="json")
        hint = self.week_item(self.n1, self.draft)["can_move"]
        self.assertFalse(hint["allowed"])
        self.move(self.n1, self.draft, 409, start_time="10:00", end_time="11:30")

    # ------------------------------------------------------------------ publiee
    def test_published_session_correction_requires_a_reason(self):
        self.publish_all()
        # Motif obligatoire, y compris pour N1 (sa portee reste son departement).
        self.move(self.n1, self.draft, 400, start_time="10:00", end_time="11:30")
        before = Notification.objects.filter(recipient=self.student1).count()
        self.move(self.n1, self.draft, 200, start_time="10:00", end_time="11:30",
                  change_reason="Salle indisponible")
        self.assertGreater(Notification.objects.filter(recipient=self.student1).count(), before)
        self.assertEqual(ScheduleSession.objects.get(pk=self.draft).status, "PUBLISHED")
        # Le doyen (N2) ne corrige pas l'EDT, meme motive.
        self.move(self.n2, self.draft, 403, start_time="14:00", end_time="15:30",
                  change_reason="Reorganisation de la semaine")
        # N3 (supervision) conserve le droit de correction motivee.
        self.move(self.n3, self.draft, 200, start_time="14:00", end_time="15:30",
                  change_reason="Reorganisation de la semaine")

    def test_cancelled_session_cannot_be_moved(self):
        self.publish_all()
        self.as_user(self.n1).post(f"{API}/sessions/{self.draft}/cancel/", {"reason": "Greve"}, format="json")
        self.assertFalse(self.week_item(self.n3, self.draft)["can_move"]["allowed"])
        self.move(self.n3, self.draft, 409, start_time="10:00", end_time="11:30", change_reason="x")

    # ------------------------------------------------------------------ P3
    def test_published_session_with_attendance_sheet_cannot_be_moved(self):
        self.publish_all()
        session = self.as_user(self.teacher).get(f"{API}/sessions/{self.draft}/").data
        self.assertEqual(p3_open(self.as_user(self.teacher), session).status_code, 201)
        item = self.week_item(self.n3, self.draft)
        self.assertTrue(item["has_attendance_sheet"])
        self.assertFalse(item["can_move"]["allowed"])
        self.assertIn("feuille de presence", item["can_move"]["reason"])
        self.move(self.n3, self.draft, 409, start_time="10:00", end_time="11:30", change_reason="x")
        self.move(self.n3, self.draft, 200, room=self.room2.pk, change_reason="Salle plus grande")  # salle : permise

    def test_draft_linked_to_an_attendance_sheet_cannot_be_moved(self):
        session = self.as_user(self.n1).get(f"{API}/sessions/{self.draft}/").data
        response = p3_open(self.as_user(self.teacher), session)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(self.week_item(self.n1, self.draft)["can_move"]["allowed"])
        self.move(self.n1, self.draft, 409, start_time="10:00", end_time="11:30")
