"""Integration M1 <-> P1 (workflows, notifications, R13) et M1 <-> P3 (presences)."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from attendance.models import AttendanceSession
from django.utils import timezone
from integrations.models import IntegrationLog
from schedule.models import ScheduleSession

from .base import API, ScheduleTestCase

ATTENDANCE = "/api/v1/attendance"


@contextmanager
def frozen_now(moment):
    """Fige ``timezone.now`` : RG-09 borne l'ouverture a l'heure de la seance."""
    with patch("django.utils.timezone.now", return_value=moment):
        yield


def session_start(session: dict):
    """Debut planifie (aware) de la seance serialisee."""
    day = date.fromisoformat(str(session["session_date"]))
    clock = time.fromisoformat(str(session["start_time"]))
    return timezone.make_aware(
        datetime.combine(day, clock), timezone.get_current_timezone()
    )


def p3_open(client, session: dict):
    """Ouvre la feuille P3 a l'heure de la seance (fenetre RG-09)."""
    with frozen_now(session_start(session)):
        return client.post(f"{ATTENDANCE}/sessions/", p3_payload(session), format="json")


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

    def open_sheet(self, session=None, user=None):
        return p3_open(self.as_user(user or self.teacher), session or self.session)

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
        a = self.open_sheet(first, user=self.teacher)
        b = self.open_sheet(second, user=self.teacher2)
        self.assertEqual((a.status_code, b.status_code), (201, 201), (a.data, b.data))
        self.assertNotEqual(a.data["id"], b.data["id"])

    def test_linked_timetable_start_governs_the_window_not_the_free_text_slot(self):
        """RG-09 : l'horaire M1 fait foi, meme si le creneau transmis est libre."""
        payload = dict(p3_payload(self.session), slot="ATELIER")
        start = session_start(self.session)
        with frozen_now(start - timedelta(minutes=1)):
            early = self.as_user(self.teacher).post(
                f"{ATTENDANCE}/sessions/", payload, format="json"
            )
        self.assertEqual(early.status_code, 409, early.data)
        self.assertFalse(AttendanceSession.objects.exists())

        with frozen_now(start):
            opened = self.as_user(self.teacher).post(
                f"{ATTENDANCE}/sessions/", payload, format="json"
            )
        self.assertEqual(opened.status_code, 201, opened.data)
        sheet = AttendanceSession.objects.get(pk=opened.data["id"])
        self.assertEqual(sheet.timetable_session_id, self.session_id)
        self.assertEqual(sheet.slot, "ATELIER")

    def test_linked_sheet_scan_stops_fifteen_minutes_after_the_timetable_start(self):
        """RG-09 : le scan d'une feuille liee suit l'horaire M1, bornee a +15 min."""
        opened = self.open_sheet()
        self.assertEqual(opened.status_code, 201, opened.data)
        session_id = opened.data["id"]
        start = session_start(self.session)
        with frozen_now(start):
            started = self.as_user(self.teacher).post(
                f"{ATTENDANCE}/sessions/{session_id}/qr/start/", {}, format="json"
            )
            self.assertEqual(started.status_code, 200, started.data)
        moment = start + timedelta(minutes=15, seconds=1)
        with frozen_now(moment):
            token = self.as_user(self.teacher).get(
                f"{ATTENDANCE}/sessions/{session_id}/qr/"
            ).data["token"]
            response = self.as_user(self.student1).post(
                f"{ATTENDANCE}/qr/scan/", {"token": token}, format="json"
            )
        self.assertEqual(response.status_code, 409, response.data)
        self.assertIn("15 minutes", str(response.data))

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
