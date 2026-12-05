"""Socle des tests M0 : reutilise les vrais objets P1 du socle M1."""
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from schedule.models import TeacherWorkloadProfile
from schedule.tests.base import ScheduleTestCase

API = "/api/v1/charges"


class ChargesTestCase(ScheduleTestCase):
    def open_campaign(self, user=None, expect=201, **overrides):
        now = timezone.now()
        payload = {
            "department": self.department.pk,
            "academic_year": self.year.pk,
            "title": "Voeux 2026",
            "opens_at": (now - timedelta(days=1)).isoformat(),
            "closes_at": (now + timedelta(days=10)).isoformat(),
        }
        payload.update(overrides)
        response = self.as_user(user or self.n1).post(f"{API}/campaigns/", payload, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def campaign_id(self, **overrides):
        return self.open_campaign(**overrides).data["id"]

    def choices(self):
        return [
            {"module": self.module.pk, "session_type": "CM", "weekly_sessions": 1},
            {"module": self.module_bd.pk, "session_type": "CM", "weekly_sessions": 1},
            {"module": self.module_l2.pk, "session_type": "CM", "weekly_sessions": 1},
        ]

    def submit(self, user=None, expect=201, submit=True, campaign_id=None, **overrides):
        payload = {"choices": self.choices(), "submit": submit, **overrides}
        response = self.as_user(user or self.teacher).post(
            f"{API}/campaigns/{campaign_id or self.campaign}/wishes/", payload, format="json"
        )
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def add_need(self, module, session_type="CM", weekly_sessions=1, expect=201):
        response = self.as_user(self.n1).post(
            f"{API}/campaigns/{self.campaign}/needs/",
            {"module": module.pk, "session_type": session_type, "weekly_sessions": weekly_sessions},
            format="json",
        )
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def generate(self, expect=201):
        response = self.as_user(self.n1).post(f"{API}/campaigns/{self.campaign}/generate/", {}, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def make_vacataire(self, teacher):
        TeacherWorkloadProfile.objects.update_or_create(
            teacher=teacher, defaults={"grade": "VACATAIRE", "weekly_reference": 6, "is_vacataire": True}
        )
