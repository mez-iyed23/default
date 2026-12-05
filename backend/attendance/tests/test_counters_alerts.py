from django.test import override_settings

from attendance.constants import AlertAudience, AlertLevel, AttendanceStatus
from attendance.models import AbsenceCounter, AttendanceAlert
from attendance.services.alerts import evaluate
from attendance.services.counters import recalculate
from attendance.tests.base import BaseAttendanceTest
from notifications.models import Notification


class CounterAlertTests(BaseAttendanceTest):
    def counter_for(self, student, module=None) -> AbsenceCounter:
        return AbsenceCounter.objects.get(student=student, module=module or self.module)

    def accept_all(self, student):
        for record in self.records_of(student):
            justification = self.submit_justification(record.pk, user=student)
            self.assertEqual(justification.status_code, 201, justification.data)
            self.client.force_authenticate(self.n1)
            decision = self.client.post(
                f"/api/v1/attendance/justifications/{justification.data['id']}/decision/",
                {"action": "ACCEPT"},
                format="json",
            )
            self.assertEqual(decision.status_code, 200, decision.data)

    def test_fifth_counted_absence_warns_the_student(self):
        """RG-12 : avertissement a la 5e absence non justifiee comptee."""
        self.absences_for(self.student1, 4)
        self.assertFalse(
            AttendanceAlert.objects.filter(
                student=self.student1, level=AlertLevel.UNJUSTIFIED_WARNING
            ).exists()
        )

        self.absences_for(self.student1, 1)
        counter = self.counter_for(self.student1)
        self.assertEqual(counter.total_sessions, 5)
        self.assertEqual(counter.absent_count, 5)
        self.assertEqual(counter.unjustified_count, 5)
        self.assertEqual(counter.counted_unjustified_count, 5)
        self.assertEqual(counter.pending_count, 0)

        alerts = AttendanceAlert.objects.filter(
            student=self.student1, level=AlertLevel.UNJUSTIFIED_WARNING
        )
        self.assertEqual(alerts.count(), 1)
        alert = alerts.get()
        self.assertEqual(alert.audience, AlertAudience.STUDENT)
        self.assertEqual(alert.threshold_value, 5)
        self.assertTrue(alert.delivered)
        # La reference est celle de la notification P1.
        self.assertTrue(alert.notification_reference.isdigit())
        self.assertTrue(
            Notification.objects.filter(
                pk=int(alert.notification_reference), recipient=self.student1
            ).exists()
        )
        # Pas encore d'alerte departement : le seuil n'est pas depasse.
        self.assertFalse(
            AttendanceAlert.objects.filter(
                student=self.student1, level=AlertLevel.UNJUSTIFIED_ALERT
            ).exists()
        )

    def test_sixth_counted_absence_alerts_student_and_department(self):
        """RG-12 : au-dela du seuil (6e absence), alerte etudiant + departement."""
        Notification.objects.all().delete()
        self.absences_for(self.student1, 6)

        alert_rows = AttendanceAlert.objects.filter(
            student=self.student1, level=AlertLevel.UNJUSTIFIED_ALERT
        )
        audiences = set(alert_rows.values_list("audience", flat=True))
        self.assertEqual(audiences, {AlertAudience.STUDENT, AlertAudience.DEPARTMENT})
        self.assertEqual(
            set(alert_rows.values_list("threshold_value", flat=True)), {6}
        )

        recipients = set(Notification.objects.values_list("recipient_id", flat=True))
        self.assertIn(self.student1.pk, recipients)
        self.assertIn(self.n1.pk, recipients)

    def test_five_justified_absences_alert_the_department(self):
        self.absences_for(self.student1, 5)
        self.accept_all(self.student1)

        counter = self.counter_for(self.student1)
        self.assertEqual(counter.justified_count, 5)
        self.assertEqual(counter.unjustified_count, 0)
        self.assertEqual(counter.pending_count, 0)

        justified_alerts = AttendanceAlert.objects.filter(
            student=self.student1, level=AlertLevel.JUSTIFIED_ALERT
        )
        self.assertEqual(justified_alerts.count(), 1)
        self.assertEqual(justified_alerts.get().audience, AlertAudience.DEPARTMENT)

    def test_alerts_are_not_duplicated(self):
        self.absences_for(self.student1, 6)
        baseline = AttendanceAlert.objects.count()
        self.assertEqual(baseline, 3)

        self.absences_for(self.student1, 1)
        self.assertEqual(AttendanceAlert.objects.count(), baseline)

        counter = self.counter_for(self.student1)
        self.assertEqual(counter.unjustified_count, 7)
        created = evaluate(counter)
        self.assertEqual(created, [])

    @override_settings(
        ATTENDANCE_THRESHOLDS={
            "UNJUSTIFIED_WARNING": 1,
            "UNJUSTIFIED_ALERT": 4,
            "JUSTIFIED_ALERT": 6,
            "MAX_UNJUSTIFIED": 4,
            "MAX_JUSTIFIED": 6,
            "MAX_ABSENCES": 4,
        }
    )
    def test_thresholds_are_configurable(self):
        self.absences_for(self.student1, 1)
        warning = AttendanceAlert.objects.get(
            student=self.student1, level=AlertLevel.UNJUSTIFIED_WARNING
        )
        self.assertEqual(warning.threshold_value, 1)
        self.assertFalse(
            AttendanceAlert.objects.filter(
                student=self.student1, level=AlertLevel.UNJUSTIFIED_ALERT
            ).exists()
        )

    def test_recalculation_is_idempotent(self):
        self.absences_for(self.student1, 2)
        counter = self.counter_for(self.student1)
        snapshot = (
            counter.total_sessions,
            counter.present_count,
            counter.absent_count,
            counter.justified_count,
            counter.unjustified_count,
            counter.pending_count,
        )

        recalculate(self.student1.pk, self.module.pk)
        recalculate(self.student1.pk, self.module.pk)
        counter.refresh_from_db()
        self.assertEqual(
            (
                counter.total_sessions,
                counter.present_count,
                counter.absent_count,
                counter.justified_count,
                counter.unjustified_count,
                counter.pending_count,
            ),
            snapshot,
        )

    def test_attendance_rate_and_present_counters(self):
        session_id = self.open_session()
        self.mark(session_id, "MAT001", AttendanceStatus.PRESENT)
        self.mark(session_id, "MAT002", AttendanceStatus.ABSENT)
        self.close_session(session_id)

        first = self.counter_for(self.student1)
        self.assertEqual(first.attendance_rate, 100)
        self.assertEqual(first.present_count, 1)

        second = self.counter_for(self.student2)
        self.assertEqual(second.attendance_rate, 0)
        self.assertEqual(second.absent_count, 1)

    def test_student_sees_only_own_counters(self):
        self.absences_for(self.student1, 1)
        self.absences_for(self.student2, 1)
        self.client.force_authenticate(self.student1)
        response = self.client.get("/api/v1/attendance/counters/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["student"], self.student1.pk)
