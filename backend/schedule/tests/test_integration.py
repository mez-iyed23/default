"""Integration M1 <-> P1 (workflows, notifications, R13) et M1 <-> P3 (presences)."""
from __future__ import annotations

from attendance.models import AttendanceSession
from integrations.models import IntegrationLog
from schedule.models import ScheduleSession

from .base import API, ScheduleTestCase

ATTENDANCE = "/api/v1/attendance"


def p3_payload(session: dict) -> dict:
    """Meme construction que ``sessionPayload`` de TeacherAttendancePage (P3)."""
    payload = {
        "module": session.get("module_id", session["module"]),
        "program": session.get("program_id", session["program"]),
        "level": session["level"],
        "slot": session["slot"],
        "session_date": session["session_date"],
        "timetable_session_id": session["id"],
    }
    payload["academic_year"] = session.get("academic_year_id", session["academic_year"])
    return payload


class AttendanceIntegrationTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.session_id = self.published_id(group_label="", session_type="TD")
        self.session = self.as_user(self.teacher).get(f"{API}/sessions/{self.session_id}/").data

    def open_sheet(self, user=None):
        return self.as_user(user or self.teacher).post(f"{ATTENDANCE}/sessions/", p3_payload(self.session), format="json")

    def test_p3_sheet_opens_from_the_timetable_session(self):
        response = self.open_sheet()
        self.assertEqual(response.status_code, 201, response.data)
        sheet = AttendanceSession.objects.get(pk=response.data["id"])
        self.assertEqual(sheet.timetable_session_id, self.session_id)
        self.assertEqual((sheet.module_id, sheet.program_id, sheet.level), (self.module.pk, self.program.pk, 1))
        self.assertEqual(sheet.slot, "08:00-09:30")
        self.assertEqual(sheet.session_date.isoformat(), self.session["session_date"])
        self.assertEqual(len(sheet.roster), 2)  # promotion GL niveau 1 (P1)
        # Rouvrir depuis l'emploi du temps retrouve la meme feuille (idempotent P3).
        self.assertEqual(self.open_sheet().data["id"], sheet.pk)

    def test_parallel_subgroups_get_distinct_p3_sheets(self):
        g1 = self.published_id(module=self.module_bd.pk, group_label="G1", start_time="10:00", end_time="11:00")
        g2 = self.published_id(module=self.module_bd.pk, group_label="G2", teacher=self.teacher2.pk,
                               room=self.room2.pk, start_time="10:00", end_time="11:00")
        first = self.as_user(self.teacher).get(f"{API}/sessions/{g1}/").data
        second = self.as_user(self.teacher2).get(f"{API}/sessions/{g2}/").data
        a = self.as_user(self.teacher).post(f"{ATTENDANCE}/sessions/", p3_payload(first), format="json")
        b = self.as_user(self.teacher2).post(f"{ATTENDANCE}/sessions/", p3_payload(second), format="json")
        self.assertEqual((a.status_code, b.status_code), (201, 201), (a.data, b.data))
        self.assertNotEqual(a.data["id"], b.data["id"])

    def test_session_with_attendance_sheet_cannot_be_cancelled_or_moved(self):
        self.assertEqual(self.open_sheet().status_code, 201)
        cancel = self.as_user(self.n1).post(f"{API}/sessions/{self.session_id}/cancel/", {"reason": "x"}, format="json")
        self.assertEqual(cancel.status_code, 409)
        move = self.as_user(self.n2).patch(
            f"{API}/sessions/{self.session_id}/", {"start_time": "10:00", "end_time": "11:30", "change_reason": "x"},
            format="json",
        )
        self.assertEqual(move.status_code, 409)
        teacher = self.as_user(self.n2).patch(
            f"{API}/sessions/{self.session_id}/", {"teacher": self.teacher2.pk, "change_reason": "x"}, format="json"
        )
        self.assertEqual(teacher.status_code, 409)
        # Une correction qui ne deplace pas la seance (salle) reste possible.
        room = self.as_user(self.n2).patch(
            f"{API}/sessions/{self.session_id}/", {"room": self.room2.pk, "change_reason": "Projecteur"}, format="json"
        )
        self.assertEqual(room.status_code, 200, room.data)
        self.assertEqual(ScheduleSession.objects.get(pk=self.session_id).status, "PUBLISHED")


class P1IntegrationTests(ScheduleTestCase):
    def test_publication_pushes_r13_event_after_commit(self):
        self.create_id()
        response = self.as_user(self.n1).post(f"{API}/publications/", {"semester": self.semester.pk}, format="json")
        with self.captureOnCommitCallbacks(execute=True):
            self.as_user(self.n2).post(f"{API}/publications/{response.data['id']}/approve/", {}, format="json")
        log = IntegrationLog.objects.filter(provider="r13").latest("pk")
        self.assertEqual(log.status, "success")
        self.assertIn("schedule.published", str(log.request_payload))

    def test_r13_failure_never_breaks_publication(self):
        from unittest.mock import patch

        self.create_id()
        response = self.as_user(self.n1).post(f"{API}/publications/", {"semester": self.semester.pk}, format="json")
        with patch("integrations.services.get_client", side_effect=RuntimeError("R13 indisponible")):
            with self.captureOnCommitCallbacks(execute=True):
                approved = self.as_user(self.n2).post(
                    f"{API}/publications/{response.data['id']}/approve/", {}, format="json"
                )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["status"], "PUBLISHED")
