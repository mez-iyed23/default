"""CDC M1 : calendrier academique, grille horaire et semaine dimanche-jeudi."""
from __future__ import annotations

from datetime import timedelta

from audit.models import AuditEvent
from schedule.calendar.services import is_blocked, slot_grid, week_bounds
from schedule.constants import CalendarKind
from schedule.models import AcademicCalendarEntry

from .base import API, ScheduleTestCase


class AcademicCalendarTests(ScheduleTestCase):
    def entry(self, **overrides):
        payload = {
            "academic_year": self.year.pk,
            "kind": CalendarKind.HOLIDAY,
            "label": "Fete nationale",
            "start_date": self.monday.isoformat(),
            "end_date": self.monday.isoformat(),
        }
        payload.update(overrides)
        return self.as_user(self.n1).post(f"{API}/calendar/", payload, format="json")

    def test_slot_grid_matches_the_cdc(self):
        response = self.as_user(self.n1).get(f"{API}/slots/")
        self.assertEqual(response.status_code, 200, response.data)
        labels = [item["label"] for item in response.data["slots"]]
        self.assertEqual(
            labels,
            ["08:00-09:30", "09:40-11:10", "11:20-12:50", "13:00-14:30", "14:40-16:10", "16:20-17:50"],
        )
        self.assertEqual(response.data["lunch_break"], {"start": "12:50", "end": "13:00"})
        self.assertEqual(response.data["week_days"], ["DIM", "LUN", "MAR", "MER", "JEU"])
        self.assertEqual(len(slot_grid()), 6)

    def test_ramadan_grid_is_used_when_configured(self):
        default = self.as_user(self.n1).get(f"{API}/slots/")
        self.assertEqual(default.status_code, 200, default.data)
        self.assertEqual(default.data["grid"], "NORMAL")
        self.assertIn("08:00-09:30", [item["label"] for item in default.data["slots"]])

        created = self.entry(
            kind=CalendarKind.RAMADAN,
            label="Ramadan",
            blocks_sessions=False,
            end_date=(self.monday + timedelta(days=5)).isoformat(),
        )
        self.assertEqual(created.status_code, 201, created.data)

        response = self.as_user(self.n1).get(
            f"{API}/slots/",
            {"date": self.monday.isoformat(), "academic_year": self.year.pk},
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["grid"], "RAMADAN")
        self.assertEqual(response.data["date"], self.monday.isoformat())
        labels = [item["label"] for item in response.data["slots"]]
        self.assertEqual(labels[0], "08:00-09:15")
        self.assertNotIn("08:00-09:30", labels)

        outside = self.monday + timedelta(days=10)
        normal = self.as_user(self.n1).get(
            f"{API}/slots/", {"date": outside.isoformat(), "academic_year": self.year.pk}
        )
        self.assertEqual(normal.data["grid"], "NORMAL")

        invalid = self.as_user(self.n1).get(f"{API}/slots/", {"date": "pas-une-date"})
        self.assertEqual(invalid.status_code, 400, invalid.data)

    def test_week_runs_from_sunday_to_thursday(self):
        start, end = week_bounds(self.monday)
        self.assertEqual(start.weekday(), 6)  # dimanche
        self.assertEqual(end.weekday(), 3)  # jeudi
        self.assertEqual((end - start).days, 4)

        response = self.as_user(self.n1).get(
            f"{API}/timetable/week/", {"date": self.monday.isoformat()}
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["days"]), 5)
        self.assertEqual(response.data["week_start"], start.isoformat())
        self.assertEqual(response.data["week_end"], end.isoformat())

    def test_session_on_weekend_is_rejected(self):
        friday = self.monday + timedelta(days=4)
        self.assertEqual(friday.weekday(), 4)
        response = self.create(expect=400, date=friday.isoformat())
        self.assertIn("date", response.data["error"]["details"])
        self.assertTrue(is_blocked(friday, self.year.pk))

    def test_session_on_holiday_is_rejected(self):
        created = self.entry()
        self.assertEqual(created.status_code, 201, created.data)
        response = self.create(expect=400)
        self.assertIn("Fete nationale", str(response.data))

    def test_ramadan_period_does_not_block_sessions(self):
        created = self.entry(
            kind=CalendarKind.RAMADAN,
            label="Ramadan",
            blocks_sessions=False,
            end_date=(self.monday + timedelta(days=29)).isoformat(),
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertFalse(created.data["blocks_sessions"])
        self.create(expect=201)
        self.assertFalse(is_blocked(self.monday, self.year.pk))

    def test_weekly_series_skips_blocked_dates(self):
        second = self.monday + timedelta(weeks=1)
        self.entry(
            label="Vacances d'hiver",
            kind=CalendarKind.VACATION,
            start_date=second.isoformat(),
            end_date=second.isoformat(),
        )
        response = self.create(
            expect=201, repeat_until=(self.monday + timedelta(weeks=2)).isoformat()
        )
        dates = [item["date"] for item in response.data["results"]]
        self.assertEqual(dates, [self.monday.isoformat(), (self.monday + timedelta(weeks=2)).isoformat()])

    def test_calendar_write_requires_admin_role(self):
        for user in (self.student1, self.teacher, self.support):
            response = self.as_user(user).post(
                f"{API}/calendar/",
                {
                    "academic_year": self.year.pk,
                    "kind": CalendarKind.HOLIDAY,
                    "label": "Test",
                    "start_date": self.monday.isoformat(),
                    "end_date": self.monday.isoformat(),
                },
                format="json",
            )
            self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(AcademicCalendarEntry.objects.count(), 0)

    def test_calendar_change_is_audited(self):
        created = self.entry()
        entry_id = created.data["id"]
        self.assertTrue(
            AuditEvent.objects.filter(action="schedule.calendar_entry_created").exists()
        )
        updated = self.as_user(self.n2).put(
            f"{API}/calendar/{entry_id}/", {"label": "Fete nationale (decalee)"}, format="json"
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["label"], "Fete nationale (decalee)")
        deleted = self.as_user(self.n2).delete(f"{API}/calendar/{entry_id}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertTrue(
            AuditEvent.objects.filter(action="schedule.calendar_entry_deleted").exists()
        )
        self.assertEqual(AcademicCalendarEntry.objects.count(), 0)

    def test_invalid_period_is_rejected(self):
        response = self.entry(end_date=(self.monday - timedelta(days=1)).isoformat())
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AcademicCalendarEntry.objects.count(), 0)

    def test_calendar_list_is_filtered_by_year(self):
        self.entry()
        response = self.as_user(self.student1).get(
            f"{API}/calendar/", {"academic_year": self.year.pk}
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)

    def test_calendar_read_is_open_to_a3_support(self):
        """CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule
        (◎) au calendrier universitaire ; seule l'ecriture lui est refusee
        (voir ``test_calendar_write_requires_admin_role``)."""
        self.entry()
        response = self.as_user(self.support).get(
            f"{API}/calendar/", {"academic_year": self.year.pk}
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)