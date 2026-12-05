"""RG-11 / RG-12 : comptage des absences par module, reglable par N1."""
from __future__ import annotations

from audit.models import AuditEvent
from attendance.constants import AlertAudience, AlertLevel
from attendance.models import AbsenceCounter, AttendanceAlert, ModuleAbsencePolicy
from attendance.services.policy import policy_for
from attendance.tests.base import API, BaseAttendanceTest


class AbsencePolicyTests(BaseAttendanceTest):
    def counter(self, student=None) -> AbsenceCounter:
        return AbsenceCounter.objects.get(student=student or self.student1, module=self.module)

    def set_policy(self, payload, user=None, expect=200):
        self.client.force_authenticate(user or self.n1)
        response = self.client.put(
            f"{API}/modules/{self.module.pk}/absence-policy/", payload, format="json"
        )
        self.assertEqual(response.status_code, expect, response.data)
        return response

    def test_default_policy_counts_module_but_not_cm(self):
        policy = policy_for(self.module.pk)
        self.assertTrue(policy.counts_toward_threshold)
        self.assertFalse(policy.cm_counted)
        self.assertEqual(policy.threshold, 5)
        self.assertFalse(policy.customized)
        self.assertFalse(ModuleAbsencePolicy.objects.exists())

    def test_cm_absences_are_not_counted_by_default(self):
        self.absences_for(self.student1, 6, session_type="CM")
        counter = self.counter()
        self.assertEqual(counter.absent_count, 6)
        self.assertEqual(counter.unjustified_count, 6)
        self.assertEqual(counter.counted_unjustified_count, 0)
        self.assertFalse(AttendanceAlert.objects.filter(student=self.student1).exists())

    def test_td_absences_are_counted(self):
        self.absences_for(self.student1, 5, session_type="TD")
        self.assertEqual(self.counter().counted_unjustified_count, 5)
        self.assertTrue(
            AttendanceAlert.objects.filter(
                student=self.student1, level=AlertLevel.UNJUSTIFIED_WARNING
            ).exists()
        )

    def test_n1_can_enable_cm_counting(self):
        self.set_policy({"cm_counted": True})
        self.absences_for(self.student1, 5, session_type="CM")
        self.assertEqual(self.counter().counted_unjustified_count, 5)
        alert = AttendanceAlert.objects.get(
            student=self.student1, level=AlertLevel.UNJUSTIFIED_WARNING
        )
        self.assertEqual(alert.threshold_value, 5)

    def test_n1_can_exclude_a_module_from_the_threshold(self):
        self.set_policy({"counts_toward_threshold": False})
        self.absences_for(self.student1, 8)
        counter = self.counter()
        self.assertEqual(counter.unjustified_count, 8)
        self.assertEqual(counter.counted_unjustified_count, 0)
        self.assertFalse(AttendanceAlert.objects.filter(student=self.student1).exists())

    def test_n1_can_lower_the_threshold(self):
        self.set_policy({"threshold": 2})
        self.absences_for(self.student1, 2)
        warning = AttendanceAlert.objects.get(
            student=self.student1, level=AlertLevel.UNJUSTIFIED_WARNING
        )
        self.assertEqual(warning.threshold_value, 2)
        self.assertFalse(
            AttendanceAlert.objects.filter(
                student=self.student1, level=AlertLevel.UNJUSTIFIED_ALERT
            ).exists()
        )

        self.absences_for(self.student1, 1)
        alerts = AttendanceAlert.objects.filter(
            student=self.student1, level=AlertLevel.UNJUSTIFIED_ALERT
        )
        self.assertEqual(
            set(alerts.values_list("audience", flat=True)),
            {AlertAudience.STUDENT, AlertAudience.DEPARTMENT},
        )

    def test_policy_change_recalculates_existing_counters(self):
        self.absences_for(self.student1, 6, session_type="CM")
        self.assertEqual(self.counter().counted_unjustified_count, 0)

        self.set_policy({"cm_counted": True})
        self.assertEqual(self.counter().counted_unjustified_count, 6)
        self.assertTrue(
            AttendanceAlert.objects.filter(
                student=self.student1, level=AlertLevel.UNJUSTIFIED_ALERT
            ).exists()
        )

    def test_policy_change_is_audited(self):
        self.set_policy({"threshold": 4, "cm_counted": True})
        event = AuditEvent.objects.filter(action="attendance.absence_policy_updated").first()
        self.assertIsNotNone(event)
        self.assertEqual(event.actor, self.n1)
        self.assertEqual(event.metadata["threshold"], 4)
        self.assertTrue(event.metadata["cm_counted"])

    def test_teacher_cannot_set_the_policy(self):
        self.set_policy({"threshold": 1}, user=self.teacher, expect=403)
        self.assertFalse(ModuleAbsencePolicy.objects.exists())

    def test_faculty_cannot_set_the_policy(self):
        self.set_policy({"threshold": 1}, user=self.n2, expect=403)

    def test_student_cannot_set_the_policy(self):
        self.set_policy({"threshold": 1}, user=self.student1, expect=403)

    def test_invalid_threshold_is_rejected(self):
        self.set_policy({"threshold": 0}, expect=400)
        self.assertFalse(ModuleAbsencePolicy.objects.exists())

    def test_get_policy_exposes_effective_values(self):
        self.set_policy({"threshold": 3, "cm_counted": True})
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/modules/{self.module.pk}/absence-policy/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["threshold"], 3)
        self.assertTrue(response.data["cm_counted"])
        self.assertTrue(response.data["customized"])

    def test_counter_api_exposes_counted_absences_and_policy_threshold(self):
        self.set_policy({"threshold": 2})
        self.absences_for(self.student1, 2)
        rows = self.counters()
        row = next(item for item in rows if item["student"] == self.student1.pk)
        self.assertEqual(row["counted_unjustified_count"], 2)
        self.assertEqual(row["threshold_value"], 2)
        self.assertTrue(row["threshold_reached"])
        self.assertTrue(row["counts_toward_threshold"])