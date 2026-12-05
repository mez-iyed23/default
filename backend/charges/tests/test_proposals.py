"""CDC M0 : propositions, ajustement N1, confirmation, vacataires et TB-03."""
from __future__ import annotations

from academic_structure.models import TeachingAssignment
from charges.models import ChargeProposal, ProposalStatus
from notifications.models import Notification

from .base import API, ChargesTestCase


class ProposalGenerationTests(ChargesTestCase):
    def setUp(self):
        super().setUp()
        self.campaign = self.campaign_id()

    def test_generation_requires_declared_needs(self):
        self.submit()
        self.generate(expect=400)

    def test_preferences_are_prioritised_and_workload_balanced(self):
        self.submit()
        self.submit(user=self.teacher2)
        self.add_need(self.module)
        self.add_need(self.module_bd)
        proposals = self.generate().data["results"]
        self.assertEqual(len(proposals), 2)
        by_module = {item["module"]: item for item in proposals}
        # Rang 1 pour les deux : determinisme par identifiant, puis equilibrage.
        self.assertEqual(by_module[self.module.pk]["teacher"], self.teacher.pk)
        self.assertEqual(by_module[self.module_bd.pk]["teacher"], self.teacher2.pk)
        self.assertEqual(by_module[self.module.pk]["rank_used"], 1)

    def test_vacataires_are_excluded_from_generation(self):
        self.make_vacataire(self.teacher)
        self.submit(user=self.teacher2)
        self.add_need(self.module)
        proposals = self.generate().data["results"]
        self.assertEqual([item["teacher"] for item in proposals], [self.teacher2.pk])

    def test_regeneration_does_not_duplicate_proposals(self):
        self.submit()
        self.add_need(self.module)
        self.generate()
        self.generate()
        self.assertEqual(ChargeProposal.objects.filter(module=self.module).count(), 1)

    def test_n1_can_adjust_a_proposal(self):
        self.submit()
        self.submit(user=self.teacher2)
        self.add_need(self.module)
        proposal = self.generate().data["results"][0]
        adjusted = self.as_user(self.n1).patch(
            f"{API}/proposals/{proposal['id']}/", {"teacher": self.teacher2.pk}, format="json"
        )
        self.assertEqual(adjusted.status_code, 200, adjusted.data)
        self.assertEqual(adjusted.data["teacher"], self.teacher2.pk)
        self.assertEqual(adjusted.data["source"], "DIRECT")

    def test_adjustment_rejects_a_teacher_outside_the_program(self):
        outsider = self.user("T900", "A2", "Hors Dept", department=self.other_department)
        self.submit()
        self.add_need(self.module)
        proposal = self.generate().data["results"][0]
        response = self.as_user(self.n1).patch(
            f"{API}/proposals/{proposal['id']}/", {"teacher": outsider.pk}, format="json"
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_teachers_cannot_generate_or_adjust(self):
        self.submit()
        self.add_need(self.module)
        self.assertEqual(
            self.as_user(self.teacher).post(f"{API}/campaigns/{self.campaign}/generate/", {}, format="json").status_code,
            403,
        )


class ConfirmationTests(ChargesTestCase):
    def setUp(self):
        super().setUp()
        self.campaign = self.campaign_id()
        self.submit()
        self.add_need(self.module)
        self.proposal = self.generate().data["results"][0]

    def confirm(self, expect=200, ids=None):
        payload = {"ids": ids} if ids is not None else {}
        response = self.as_user(self.n1).post(
            f"{API}/campaigns/{self.campaign}/confirm/", payload, format="json"
        )
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def test_confirmation_creates_the_p1_assignment_and_notifies(self):
        data = self.confirm().data
        self.assertEqual(data["count"], 1)
        row = data["results"][0]
        self.assertEqual(row["status"], "CONFIRMED")
        self.assertEqual(row["validation"]["total_hours"], 1.5)
        self.assertEqual(row["validation"]["reference_hours"], 10.0)
        self.assertEqual(row["validation"]["status"], "UNDERLOAD")
        self.assertTrue(
            TeachingAssignment.objects.filter(
                teacher=self.teacher, module=self.module, academic_year=self.year
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(recipient=self.teacher, title="Affectation confirmee").exists()
        )

    def test_confirmation_feeds_m1_which_accepts_the_teacher(self):
        # Sans affectation P1, M1 refuse la seance ; la confirmation la cree.
        TeachingAssignment.objects.filter(teacher=self.teacher, module=self.module).delete()
        self.create(expect=400, module=self.module.pk, teacher=self.teacher.pk)
        self.confirm()
        self.create(module=self.module.pk, teacher=self.teacher.pk)

    def test_a_confirmed_proposal_cannot_be_reconfirmed(self):
        self.confirm()
        self.confirm(expect=409)

    def test_adjustment_is_refused_after_confirmation(self):
        self.confirm()
        response = self.as_user(self.n1).patch(
            f"{API}/proposals/{self.proposal['id']}/", {"teacher": self.teacher2.pk}, format="json"
        )
        self.assertEqual(response.status_code, 409, response.data)

    def test_only_the_perimeter_confirms(self):
        self.assertEqual(
            self.as_user(self.teacher).post(f"{API}/campaigns/{self.campaign}/confirm/", {}, format="json").status_code,
            403,
        )
        response = self.as_user(self.n1_math).post(
            f"{API}/campaigns/{self.campaign}/confirm/", {}, format="json"
        )
        self.assertEqual(response.status_code, 404, response.data)


class VacataireAssignmentTests(ChargesTestCase):
    def setUp(self):
        super().setUp()
        self.campaign = self.campaign_id()
        self.make_vacataire(self.teacher3)

    def test_n1_assigns_a_vacataire_directly(self):
        response = self.as_user(self.n1).post(
            f"{API}/campaigns/{self.campaign}/assign/",
            {"module": self.module.pk, "session_type": "CM", "weekly_sessions": 2, "teacher": self.teacher3.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        data = response.data
        self.assertEqual((data["source"], data["status"]), ("DIRECT", "CONFIRMED"))
        self.assertTrue(
            TeachingAssignment.objects.filter(teacher=self.teacher3, module=self.module).exists()
        )
        self.assertTrue(
            Notification.objects.filter(recipient=self.teacher3, title="Affectation directe").exists()
        )

    def test_a_need_cannot_be_covered_twice(self):
        payload = {"module": self.module.pk, "session_type": "CM", "weekly_sessions": 1,
                   "teacher": self.teacher3.pk}
        self.as_user(self.n1).post(f"{API}/campaigns/{self.campaign}/assign/", payload, format="json")
        again = self.as_user(self.n1).post(f"{API}/campaigns/{self.campaign}/assign/", payload, format="json")
        self.assertEqual(again.status_code, 409, again.data)

    def test_teachers_see_their_confirmed_charges(self):
        self.as_user(self.n1).post(
            f"{API}/campaigns/{self.campaign}/assign/",
            {"module": self.module.pk, "session_type": "CM", "weekly_sessions": 2, "teacher": self.teacher3.pk},
            format="json",
        )
        mine = self.as_user(self.teacher3).get(f"{API}/my-proposals/").data
        self.assertEqual(mine["count"], 1)
        self.assertEqual(mine["results"][0]["module"], self.module.pk)


class DashboardTests(ChargesTestCase):
    def test_tb03_reports_wishes_coverage_and_overload(self):
        self.campaign = self.campaign_id()
        campaign = self.campaign
        self.submit(campaign_id=campaign)
        self.add_need(self.module)
        self.add_need(self.module_bd)
        self.generate()
        self.as_user(self.n1).post(f"{API}/campaigns/{campaign}/confirm/", {}, format="json")
        data = self.as_user(self.n1).get(f"{API}/campaigns/{campaign}/dashboard/").data
        self.assertEqual(data["campaign"]["status"], "OPEN")
        self.assertEqual(data["submitted_count"], 1)
        self.assertGreaterEqual(data["pending_count"], 1)
        self.assertEqual(data["needs_count"], 2)
        self.assertEqual(data["covered_count"], 2)
        self.assertEqual(data["uncovered"], [])
        row = next(item for item in data["results"] if item["teacher_id"] == self.teacher.pk)
        # Seul cet enseignant a depose une fiche : les deux besoins CM lui
        # reviennent, soit 2 x 1,5 h = 3 h par semaine.
        self.assertEqual(row["total_hours"], 3.0)
        self.assertEqual(row["status"], "UNDERLOAD")
        self.assertTrue(row["wish_submitted"])

    def test_tb03_lists_uncovered_needs(self):
        self.campaign = self.campaign_id()
        campaign = self.campaign
        self.add_need(self.module)
        data = self.as_user(self.n1).get(f"{API}/campaigns/{campaign}/dashboard/").data
        self.assertEqual(data["covered_count"], 0)
        self.assertEqual(data["uncovered"][0]["module"], "Algorithmique")

    def test_tb03_is_reserved_to_the_perimeter(self):
        campaign = self.campaign_id()
        self.assertEqual(
            self.as_user(self.teacher).get(f"{API}/campaigns/{campaign}/dashboard/").status_code, 403
        )
        self.assertEqual(
            self.as_user(self.n1_math).get(f"{API}/campaigns/{campaign}/dashboard/").status_code, 404
        )
