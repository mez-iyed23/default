"""CDC M0 / RG-17 / RG-22 : campagnes de voeux."""
from __future__ import annotations

from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from audit.models import AuditEvent
from charges.models import ChargeProposal, WishCampaign, WishStatus
from notifications.models import Notification

from .base import API, ChargesTestCase


class CampaignLifecycleTests(ChargesTestCase):
    def test_n1_opens_a_campaign_and_notifies_teachers(self):
        campaign = self.open_campaign()
        data = campaign.data
        self.assertEqual(data["status"], "OPEN")
        self.assertEqual(data["department_code"], "INFO")
        self.assertTrue(
            Notification.objects.filter(recipient=self.teacher, title="Campagne de voeux ouverte").exists()
        )
        self.assertTrue(AuditEvent.objects.filter(action="charges.campaign_opened").exists())

    def test_only_scoped_admins_open_campaigns(self):
        self.open_campaign(user=self.teacher, expect=403)
        self.open_campaign(user=self.student1, expect=403)
        self.open_campaign(user=self.n1_math, expect=403)
        self.open_campaign(user=self.n2)  # faculte : autorise

    def test_single_campaign_per_department_and_year(self):
        self.open_campaign()
        self.open_campaign(expect=409)

    def test_invalid_window_is_rejected(self):
        now = timezone.now()
        self.open_campaign(expect=400, closes_at=(now - timedelta(days=2)).isoformat())
        self.open_campaign(expect=400, opens_at=(now + timedelta(days=2)).isoformat(),
                           closes_at=(now + timedelta(days=1)).isoformat())

    def test_close_campaign_blocks_new_submissions(self):
        campaign = self.open_campaign().data["id"]
        closed = self.as_user(self.n1).post(f"{API}/campaigns/{campaign}/close/", {}, format="json")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data["status"], "CLOSED")
        self.submit(campaign_id=campaign, expect=409)

    def test_teacher_sees_open_campaigns_of_their_department_only(self):
        self.open_campaign()
        listing = self.as_user(self.teacher).get(f"{API}/campaigns/").data
        self.assertEqual(listing["count"], 1)
        self.assertEqual(self.as_user(self.outsider).get(f"{API}/campaigns/").data["count"], 0)

    def test_reminder_two_days_before_closure(self):
        self.open_campaign(closes_at=(timezone.now() + timedelta(days=1)).isoformat())
        call_command("send_wish_reminders")
        self.assertTrue(
            Notification.objects.filter(recipient=self.teacher, title="Rappel : campagne de voeux").exists()
        )
        self.assertIsNotNone(WishCampaign.objects.get().reminder_sent_at)
        # Idempotent : un second passage n'envoie plus rien.
        call_command("send_wish_reminders")
        self.assertEqual(
            Notification.objects.filter(recipient=self.teacher, title="Rappel : campagne de voeux").count(), 1
        )

    def test_no_reminder_when_closure_is_far_away(self):
        self.open_campaign()
        call_command("send_wish_reminders")
        self.assertFalse(
            Notification.objects.filter(recipient=self.teacher, title="Rappel : campagne de voeux").exists()
        )


class WishSubmissionTests(ChargesTestCase):
    def setUp(self):
        super().setUp()
        self.campaign = self.campaign_id()

    def test_teacher_submits_three_ranked_choices(self):
        data = self.submit().data
        self.assertEqual(data["status"], "SUBMITTED")
        self.assertEqual(len(data["choices"]), 3)
        self.assertEqual([choice["rank"] for choice in data["choices"]], [1, 2, 3])
        self.assertTrue(
            Notification.objects.filter(recipient=self.n1, title="Fiche de voeux deposee").exists()
        )
        self.assertTrue(AuditEvent.objects.filter(action="charges.wishes_saved").exists())

    def test_submission_requires_three_choices(self):
        payload = {"choices": self.choices()[:2], "submit": True}
        response = self.as_user(self.teacher).post(
            f"{API}/campaigns/{self.campaign}/wishes/", payload, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_draft_tolerates_fewer_choices_and_can_be_completed(self):
        draft = self.submit(submit=False, choices=self.choices()[:1]).data
        self.assertEqual(draft["status"], "DRAFT")
        final = self.submit().data
        self.assertEqual(final["status"], "SUBMITTED")
        self.assertEqual(len(final["choices"]), 3)

    def test_choices_can_be_edited_until_closure(self):
        self.submit()
        changed = [
            {"module": self.module_bd.pk, "session_type": "TD", "weekly_sessions": 2},
            {"module": self.module.pk, "session_type": "CM", "weekly_sessions": 1},
            {"module": self.module_l2.pk, "session_type": "CM", "weekly_sessions": 1},
        ]
        data = self.submit(choices=changed).data
        self.assertEqual(len(data["choices"]), 3)
        by_module = {choice["module"]: choice for choice in data["choices"]}
        self.assertEqual(by_module[self.module_bd.pk]["session_type"], "TD")
        self.assertEqual(by_module[self.module_bd.pk]["weekly_sessions"], 2)

    def test_vacataires_do_not_submit_wishes(self):
        self.make_vacataire(self.teacher)
        self.submit(expect=403)

    def test_teacher_outside_the_department_cannot_submit(self):
        # Objet hors perimetre : convention du socle = 404 (pas de fuite par id).
        self.submit(user=self.outsider, expect=404)

    def test_module_outside_the_department_is_rejected(self):
        payload = {
            "choices": [
                {"module": self.other_module.pk, "session_type": "CM"},
                {"module": self.module_bd.pk, "session_type": "CM"},
                {"module": self.module_l2.pk, "session_type": "CM"},
            ],
            "submit": True,
        }
        response = self.as_user(self.teacher).post(
            f"{API}/campaigns/{self.campaign}/wishes/", payload, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_duplicate_rank_and_module_are_rejected(self):
        payload = {
            "choices": [
                {"module": self.module.pk, "session_type": "CM", "rank": 1},
                {"module": self.module_bd.pk, "session_type": "CM", "rank": 1},
                {"module": self.module_l2.pk, "session_type": "CM", "rank": 3},
            ],
            "submit": True,
        }
        response = self.as_user(self.teacher).post(
            f"{API}/campaigns/{self.campaign}/wishes/", payload, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_slot_preferences_are_validated(self):
        data = self.submit(
            preferred_slots=["Lundi 08:00-09:30"], unavailable_slots=["Mardi 13:00-14:30"]
        ).data
        self.assertEqual(data["preferred_slots"], ["Lundi 08:00-09:30"])
        self.submit(expect=400, preferred_slots=["Lundi 08:00-11:30"])
        self.submit(expect=400, preferred_slots=["Lundi 08:00-09:30"],
                    unavailable_slots=["Lundi 08:00-09:30"])

    def test_teacher_reads_back_their_sheet(self):
        self.submit()
        sheet = self.as_user(self.teacher).get(f"{API}/campaigns/{self.campaign}/wishes/").data
        self.assertEqual(sheet["status"], "SUBMITTED")
        self.assertEqual(len(sheet["choices"]), 3)
        empty = self.as_user(self.teacher2).get(f"{API}/campaigns/{self.campaign}/wishes/").data
        self.assertIsNone(empty["status"])

    def test_n1_tracks_submitted_sheets(self):
        self.submit()
        listing = self.as_user(self.n1).get(f"{API}/campaigns/{self.campaign}/sheets/").data
        self.assertEqual(listing["submitted"], 1)
        self.assertEqual(listing["results"][0]["teacher_matricule"], "T001")
        self.assertEqual(self.as_user(self.n1_math).get(f"{API}/campaigns/{self.campaign}/sheets/").status_code, 404)

    def test_closed_campaign_freezes_the_sheet(self):
        self.submit()
        self.as_user(self.n1).post(f"{API}/campaigns/{self.campaign}/close/", {}, format="json")
        self.submit(expect=409)
        sheet = self.as_user(self.teacher).get(f"{API}/campaigns/{self.campaign}/wishes/").data
        self.assertEqual(sheet["status"], WishStatus.SUBMITTED)
        self.assertEqual(ChargeProposal.objects.count(), 0)
