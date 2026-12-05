"""CDC M0 : parametrage du departement (RG-02, RG-15, RG-18) et son integration
reelle dans la grille, les conflits, les editions et les charges."""
from __future__ import annotations

from datetime import time, timedelta

from schedule.department_settings import services as dept_services
from schedule.models import DepartmentSettings, DepartmentTimeSlot, GradeReferenceLoad

from .base import API, ScheduleTestCase


class DepartmentSettingsApiTests(ScheduleTestCase):
    def payload_for(self, **overrides):
        data = {
            "department": self.department.pk,
            "academic_year": self.year.pk,
            "break_start": "12:50",
            "break_duration_minutes": 10,
            "slots_normal": [
                {"start": "08:00", "end": "09:30"},
                {"start": "09:40", "end": "11:10"},
            ],
            "slots_ramadan": [{"start": "08:00", "end": "09:15"}],
            "workload_td_weight": 0.8,
            "workload_tp_weight": 0.4,
            "grade_reference": {"PROFESSEUR": 7},
        }
        data.update(overrides)
        return data

    def test_get_without_configuration_returns_cdc_defaults(self):
        response = self.as_user(self.n1).get(
            f"{API}/department-settings/", {"department": self.department.pk, "academic_year": self.year.pk}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["is_customized"])
        self.assertEqual(response.data["slots"]["NORMAL"][0], {"start": "08:00", "end": "09:30"})
        self.assertEqual(response.data["workload_weights"], {"CM": 1.0, "TD": 1.0, "TP": 0.5})

    def test_n1_can_configure_their_own_department(self):
        response = self.as_user(self.n1).put(f"{API}/department-settings/", self.payload_for(), format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["is_customized"])
        self.assertEqual(response.data["slots"]["NORMAL"], [
            {"start": "08:00", "end": "09:30"}, {"start": "09:40", "end": "11:10"},
        ])
        self.assertEqual(response.data["workload_weights"], {"CM": 1.0, "TD": 0.8, "TP": 0.4})
        self.assertEqual(response.data["grade_reference"]["PROFESSEUR"], 7.0)
        # Les grades non saisis gardent leur defaut CDC.
        self.assertEqual(response.data["grade_reference"]["VACATAIRE"], 6.0)
        self.assertEqual(DepartmentSettings.objects.count(), 1)
        self.assertEqual(DepartmentTimeSlot.objects.filter(grid="NORMAL").count(), 2)
        self.assertEqual(GradeReferenceLoad.objects.count(), 1)

    def test_n1_cannot_configure_another_department(self):
        response = self.as_user(self.n1_math).put(f"{API}/department-settings/", self.payload_for(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_teacher_cannot_write(self):
        response = self.as_user(self.teacher).put(f"{API}/department-settings/", self.payload_for(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_update_is_idempotent_and_keeps_one_row(self):
        self.as_user(self.n1).put(f"{API}/department-settings/", self.payload_for(), format="json")
        response = self.as_user(self.n1).put(
            f"{API}/department-settings/",
            self.payload_for(slots_normal=[{"start": "08:00", "end": "10:00"}]),
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(DepartmentSettings.objects.count(), 1)
        self.assertEqual(DepartmentTimeSlot.objects.filter(grid="NORMAL").count(), 1)
        self.assertEqual(response.data["slots"]["NORMAL"], [{"start": "08:00", "end": "10:00"}])

    def test_slot_overlapping_break_is_rejected(self):
        response = self.as_user(self.n1).put(
            f"{API}/department-settings/",
            self.payload_for(slots_normal=[{"start": "11:30", "end": "13:05"}]),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("slots_normal", response.data["error"]["details"])

    def test_overlapping_slots_are_rejected(self):
        response = self.as_user(self.n1).put(
            f"{API}/department-settings/",
            self.payload_for(slots_normal=[
                {"start": "08:00", "end": "09:30"}, {"start": "09:00", "end": "10:00"},
            ]),
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_negative_weight_is_rejected(self):
        response = self.as_user(self.n1).put(
            f"{API}/department-settings/", self.payload_for(workload_td_weight=-1), format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_audit_event_is_logged(self):
        from audit.models import AuditEvent

        self.as_user(self.n1).put(f"{API}/department-settings/", self.payload_for(), format="json")
        self.assertTrue(AuditEvent.objects.filter(action="schedule.department_settings_created").exists())


class DepartmentSettingsIntegrationTests(ScheduleTestCase):
    """Le parametrage influence reellement la grille, les conflits et les charges."""

    def setUp(self):
        super().setUp()
        dept_services.upsert(
            actor=self.n1,
            department=self.department,
            academic_year=self.year,
            data={
                "break_start": "12:00",
                "break_duration_minutes": 30,
                "slots_normal": [{"start": "08:00", "end": "10:00"}, {"start": "10:30", "end": "12:00"}],
                "workload_td_weight": 2.0,
                "workload_tp_weight": 1.0,
                "grade_reference": {"ASSISTANT": 20},
            },
        )

    def test_slot_grid_reflects_department_configuration(self):
        from schedule.calendar.services import slot_grid

        grid = slot_grid(self.monday, self.year.pk, self.department.pk)
        self.assertEqual([slot["label"] for slot in grid], ["08:00-10:00", "10:30-12:00"])
        # Un autre departement, non parametre, garde la grille CDC par defaut.
        default_grid = slot_grid(self.monday, self.year.pk, self.other_department.pk)
        self.assertEqual(len(default_grid), 6)

    def test_session_creation_uses_department_break(self):
        """Un creneau qui chevauche l'ancienne pause (12:50) mais pas la nouvelle (12:00-12:30) est accepte."""
        response = self.create(start_time="12:30", end_time="13:30", expect=201)
        self.assertEqual(response.status_code, 201)

    def test_session_creation_rejects_the_new_break(self):
        response = self.create(start_time="12:15", end_time="13:00", expect=400)
        self.assertIn("start_time", response.data["error"]["details"])

    def test_off_grid_warning_uses_department_slots(self):
        from schedule.conflict_detection.services import find_warnings

        warnings = find_warnings(
            day=self.monday, start=time(8, 0), end=time(10, 0), program_id=self.program.pk,
            academic_year_id=self.year.pk,
        )
        self.assertFalse(any(item["code"] == "OFF_GRID" for item in warnings))
        warnings = find_warnings(
            day=self.monday, start=time(8, 0), end=time(9, 30), program_id=self.program.pk,
            academic_year_id=self.year.pk,
        )
        self.assertTrue(any(item["code"] == "OFF_GRID" for item in warnings))

    def test_workload_report_uses_department_weights(self):
        from schedule.models import TeacherWorkloadProfile
        from schedule.reports.services import teacher_workload

        TeacherWorkloadProfile.objects.create(teacher=self.teacher, grade="ASSISTANT")
        self.create(start_time="08:00", end_time="10:00")  # CM (defaut)
        self.create(session_type="TD", start_time="10:30", end_time="12:00")
        data = teacher_workload(user=self.n1, date_from=self.sunday_of(self.monday), date_to=self.thursday_of(self.monday))
        row = next(item for item in data["results"] if item["teacher_id"] == self.teacher.pk)
        # CM (1 x 1.0) + TD (1 x 2.0) = 3.0 ; x 1.5h = 4.5h sur 1 semaine.
        self.assertEqual(row["total_hours"], 4.5)
        # Le profil individuel (weekly_reference par defaut 10h) prime sur la
        # charge de reference du departement : RG-18 n'ecrase pas un reglage
        # deja saisi pour cet enseignant.
        self.assertEqual(row["reference_hours"], 10.0)

    def sunday_of(self, day):
        return day - timedelta(days=(day.weekday() + 1) % 7)

    def thursday_of(self, day):
        return self.sunday_of(day) + timedelta(days=4)
