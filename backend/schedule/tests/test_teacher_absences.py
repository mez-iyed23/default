"""CDC M3 : absences enseignants (declaration, presumption RG-14, regularisation,
decision N1, visibilite etudiants, tableau de bord TB-02).
"""
from __future__ import annotations

from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from audit.models import AuditEvent
from notifications.models import Notification
from schedule.constants import QR_NO_SHOW_DELAY_MINUTES
from schedule.models import ScheduleSession, TeacherAbsence
from schedule.teacher_absences.services import detect_presumed_absences

from .base import API, ScheduleTestCase


class TeacherAbsenceTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.session_id = self.published_id()
        self.session = ScheduleSession.objects.get(pk=self.session_id)

    def declare(self, user=None, expect=201, reason="Malade", session_id=None):
        response = self.as_user(user or self.teacher).post(
            f"{API}/sessions/{session_id or self.session_id}/absence/", {"reason": reason}, format="json"
        )
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def decide(self, action, user=None, expect=200, reason="", absence_id=None):
        absence_id = absence_id or TeacherAbsence.objects.get().pk
        response = self.as_user(user or self.n1).post(
            f"{API}/teacher-absences/{absence_id}/decision/", {"action": action, "reason": reason}, format="json"
        )
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    # ------------------------------------------------------------------ declaration
    def test_teacher_declares_an_absence_and_n1_is_notified(self):
        data = self.declare().data
        self.assertEqual(data["kind"], "DECLARED")
        self.assertEqual(data["status"], "DECLARED")
        self.assertEqual(data["session"], self.session_id)
        self.assertTrue(
            Notification.objects.filter(recipient=self.n1, title="Absence enseignant declaree").exists()
        )
        self.assertTrue(AuditEvent.objects.filter(action="schedule.teacher_absence_declared").exists())
        self.assertEqual(ScheduleSession.objects.get(pk=self.session_id).status, "PUBLISHED")

    def test_reason_is_required(self):
        self.declare(expect=400, reason="")

    def test_another_teacher_cannot_declare(self):
        # Convention M1 : un objet hors perimetre repond 404 (pas de fuite par id).
        self.declare(user=self.teacher2, expect=404)

    def test_student_cannot_declare(self):
        self.declare(user=self.student1, expect=403)

    def test_only_one_open_absence_per_session(self):
        self.declare()
        self.declare(expect=409)

    def test_absence_cannot_be_declared_after_the_session_started(self):
        past = self.past_session(minutes_ago=30)
        self.declare(expect=409, session_id=past.pk)

    # ------------------------------------------------------------------ presumption (RG-14)
    def past_session(self, *, minutes_ago=20, teacher=None, room=None):
        """Seance publiee dont le debut est passe (creee hors API : date du jour)."""
        moment = timezone.localtime() - timedelta(minutes=minutes_ago)
        return ScheduleSession.objects.create(
            module=self.module,
            program=self.program,
            semester=self.semester,
            academic_year=self.year,
            level=1,
            teacher=teacher or self.teacher,
            room=room or self.room,
            session_type="CM",
            date=moment.date(),
            start_time=moment.time().replace(second=0, microsecond=0),
            end_time=(moment + timedelta(minutes=90)).time().replace(second=0, microsecond=0),
            status="PUBLISHED",
            published_at=timezone.now() - timedelta(days=1),
        )

    def test_presumed_absence_after_the_no_show_delay(self):
        session = self.past_session(minutes_ago=QR_NO_SHOW_DELAY_MINUTES + 5)
        created = detect_presumed_absences()
        self.assertEqual([item.session_id for item in created], [session.pk])
        absence = created[0]
        self.assertEqual(absence.kind, "PRESUMED")
        self.assertEqual(absence.status, "PRESUMED")
        self.assertTrue(
            Notification.objects.filter(recipient=self.n1, title="Absence enseignant presumee").exists()
        )
        self.assertTrue(AuditEvent.objects.filter(action="schedule.teacher_absence_presumed").exists())

    def test_no_presumed_absence_before_the_no_show_delay(self):
        self.past_session(minutes_ago=max(1, QR_NO_SHOW_DELAY_MINUTES - 2))
        self.assertEqual(detect_presumed_absences(), [])

    def test_opened_attendance_prevents_presumed_absence(self):
        from attendance.models import AttendanceSession

        session = self.past_session(minutes_ago=20)
        AttendanceSession.objects.create(
            timetable_session_id=session.pk,
            module=self.module,
            program=self.program,
            level=1,
            academic_year=self.year,
            teacher=self.teacher,
            session_date=session.date,
            slot="08:00-09:30",
        )
        self.assertEqual(detect_presumed_absences(), [])

    def test_detection_is_idempotent(self):
        self.past_session(minutes_ago=20)
        detect_presumed_absences()
        self.assertEqual(detect_presumed_absences(), [])
        self.assertEqual(TeacherAbsence.objects.count(), 1)

    def test_management_command_detects(self):
        self.past_session(minutes_ago=20)
        call_command("detect_presumed_absences")
        self.assertEqual(TeacherAbsence.objects.filter(kind="PRESUMED").count(), 1)

    # ------------------------------------------------------------------ regularisation
    def test_teacher_regularizes_a_presumed_absence(self):
        self.past_session(minutes_ago=20)
        detect_presumed_absences()
        absence = TeacherAbsence.objects.get()
        response = self.as_user(self.teacher).post(
            f"{API}/teacher-absences/{absence.pk}/regularize/", {"reason": "J'ai oublie d'ouvrir la presence"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "REGULARIZED")
        self.assertTrue(
            Notification.objects.filter(recipient=self.n1, title="Absence enseignant regularisee").exists()
        )

    def test_only_the_concerned_teacher_can_regularize(self):
        self.declare()
        absence = TeacherAbsence.objects.get()
        response = self.as_user(self.teacher2).post(
            f"{API}/teacher-absences/{absence.pk}/regularize/", {"reason": "Oubli"}, format="json"
        )
        self.assertEqual(response.status_code, 404, response.data)

    # ------------------------------------------------------------------ decision N1
    def test_n1_confirms_and_students_see_the_cancelled_session(self):
        self.declare()
        data = self.decide("CONFIRM").data
        self.assertEqual(data["status"], "CONFIRMED")
        session = ScheduleSession.objects.get(pk=self.session_id)
        self.assertEqual(session.status, "CANCELLED")
        week = self.as_user(self.student1).get(f"{API}/timetable/week/", {"date": self.monday.isoformat()}).data
        cancelled = [item for day in week["days"] for item in day["sessions"] if item["id"] == self.session_id]
        self.assertEqual(len(cancelled), 1)
        self.assertEqual(cancelled[0]["status"], "CANCELLED")
        self.assertTrue(
            Notification.objects.filter(recipient=self.student1, title="Absence enseignant confirmee").exists()
        )

    def test_n1_clears_the_absence_and_keeps_the_session(self):
        self.declare()
        data = self.decide("CLEAR", reason="L'enseignant a confirme sa presence").data
        self.assertEqual(data["status"], "CLEARED")
        self.assertEqual(ScheduleSession.objects.get(pk=self.session_id).status, "PUBLISHED")

    def test_clearing_requires_a_reason(self):
        self.declare()
        self.decide("CLEAR", expect=400)

    def test_decision_is_reserved_to_the_perimeter(self):
        self.declare()
        self.decide("CONFIRM", user=self.n1_math, expect=404)  # hors perimetre
        self.decide("CONFIRM", user=self.teacher, expect=403)
        self.decide("CONFIRM", user=self.student1, expect=403)

    def test_a_decided_absence_cannot_be_decided_twice(self):
        self.declare()
        self.decide("CONFIRM")
        self.decide("CLEAR", expect=409, reason="Erreur")

    # ------------------------------------------------------------------ tableau de bord
    def test_dashboard_counts_and_perimeter(self):
        self.declare()
        data = self.as_user(self.n1).get(f"{API}/teacher-absences/").data
        self.assertEqual(data["open_count"], 1)
        self.assertEqual(data["counts"]["DECLARED"], 1)
        self.assertEqual(data["results"][0]["session_detail"]["module"], "Algorithmique")
        self.assertEqual(self.as_user(self.n1_math).get(f"{API}/teacher-absences/").data["count"], 0)

    def test_teacher_sees_only_their_own_absences(self):
        self.declare()
        data = self.as_user(self.teacher).get(f"{API}/teacher-absences/").data
        self.assertEqual(data["count"], 1)
        self.assertEqual(self.as_user(self.teacher2).get(f"{API}/teacher-absences/").data["count"], 0)

    def test_students_cannot_read_the_dashboard(self):
        self.assertEqual(self.as_user(self.student1).get(f"{API}/teacher-absences/").status_code, 403)