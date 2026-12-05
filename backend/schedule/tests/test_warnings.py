"""CDC M1/M0 : avertissements non bloquants (indisponibilite, dette RG-21)."""
from __future__ import annotations

from datetime import datetime, time, timezone as dt_timezone

from academic_structure.models import DebtEnrollment
from charges.models import TeacherWish, WishCampaign

from .base import API, ScheduleTestCase


class WarningTests(ScheduleTestCase):
    def warning_codes(self, **overrides) -> set[str]:
        response = self.as_user(self.n1).post(
            f"{API}/sessions/conflicts/", self.payload(**overrides), format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        return {warning["code"] for warning in response.data["warnings"]}

    def test_off_grid_slot_is_flagged_but_not_blocking(self):
        codes = self.warning_codes(start_time="08:30", end_time="10:00")
        self.assertIn("OFF_GRID", codes)

    def test_teacher_unavailability_from_wishes_is_a_warning(self):
        campaign = WishCampaign.objects.create(
            academic_year=self.year,
            department=self.department,
            title="Voeux 2025-2026",
            opens_at=datetime(2025, 9, 1, tzinfo=dt_timezone.utc),
            closes_at=datetime(2026, 1, 31, tzinfo=dt_timezone.utc),
        )
        TeacherWish.objects.create(
            campaign=campaign,
            teacher=self.teacher,
            unavailable_slots=["Lundi 08:00-09:30"],
        )
        self.assertIn("TEACHER_UNAVAILABLE", self.warning_codes())

    def test_teacher_unavailability_ignores_other_slots(self):
        campaign = WishCampaign.objects.create(
            academic_year=self.year,
            department=self.department,
            title="Voeux 2025-2026",
            opens_at=datetime(2025, 9, 1, tzinfo=dt_timezone.utc),
            closes_at=datetime(2026, 1, 31, tzinfo=dt_timezone.utc),
        )
        TeacherWish.objects.create(
            campaign=campaign,
            teacher=self.teacher,
            unavailable_slots=["Jeudi 14:00-15:30"],
        )
        self.assertNotIn("TEACHER_UNAVAILABLE", self.warning_codes())

    def test_debt_student_overlap_with_original_cohort_is_a_warning(self):
        DebtEnrollment.objects.create(
            student=self.outsider,
            module=self.module_bd,
            academic_year=self.year,
            original_program=self.other_program,
            original_level=1,
        )
        # Cours de la cohorte d'origine de l'etudiant en dette (MI L1).
        self.create(
            user=self.n1_math,
            module=self.other_module.pk,
            teacher=self.teacher2.pk,
            room=self.room2.pk,
            start_time="08:00",
            end_time="09:30",
        )
        response = self.as_user(self.n1).post(
            f"{API}/sessions/conflicts/",
            self.payload(module=self.module_bd.pk, start_time="08:30", end_time="10:00"),
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        codes = {warning["code"] for warning in response.data["warnings"]}
        self.assertIn("DEBT_OVERLAP", codes)
        debt_warning = next(w for w in response.data["warnings"] if w["code"] == "DEBT_OVERLAP")
        self.assertIn("MAT900", debt_warning["details"]["students"])

    def test_no_debt_warning_without_overlap(self):
        DebtEnrollment.objects.create(
            student=self.outsider,
            module=self.module_bd,
            academic_year=self.year,
            original_program=self.other_program,
            original_level=1,
        )
        self.assertNotIn("DEBT_OVERLAP", self.warning_codes(module=self.module_bd.pk))
