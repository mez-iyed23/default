"""Tests du workflow partagé."""

from __future__ import annotations

from django.test import TestCase

from core.exceptions import ConflictError, PermissionDeniedError
from core.testing import P1APITestCase
from notifications.models import Notification
from workflows.models import WorkflowRequest
from workflows.services import (
    approve_request,
    can_decide,
    cancel_request,
    register_scope_resolver,
    reject_request,
    submit_request,
)


class WorkflowServiceTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        self.teacher = User.objects.create_user(
            matricule="ENS800", password="MotDePasse!2026", first_name="E", last_name="N"
        )
        self.supervisor = User.objects.create_user(
            matricule="SUP800", password="MotDePasse!2026", first_name="S", last_name="U"
        )
        from authorization.services import assign_role

        assign_role(self.supervisor, "N2", actor=None)

    def _submit(self):
        return submit_request(
            actor=self.teacher,
            request_type=WorkflowRequest.Type.SCHEDULE_PUBLICATION,
            title="Publication EDT S1",
            description="Emploi du temps du semestre 1",
            payload={"semester": 1},
        )

    def test_submission_creates_open_request_and_notifies_author(self):
        workflow = self._submit()
        self.assertEqual(workflow.status, WorkflowRequest.Status.SUBMITTED)
        self.assertTrue(workflow.is_open)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.teacher, title="Demande enregistrée"
            ).exists()
        )

    def test_supervisor_can_approve_and_author_is_notified(self):
        workflow = self._submit()
        approved = approve_request(workflow, actor=self.supervisor, reason="Conforme")
        self.assertEqual(approved.status, WorkflowRequest.Status.APPROVED)
        self.assertEqual(approved.decided_by, self.supervisor)
        self.assertIsNotNone(approved.decided_at)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.teacher, title="Demande approuvée"
            ).exists()
        )

    def test_author_cannot_approve_own_request(self):
        workflow = self._submit()
        with self.assertRaises(PermissionDeniedError):
            approve_request(workflow, actor=self.teacher)

    def test_double_decision_is_rejected(self):
        workflow = self._submit()
        approve_request(workflow, actor=self.supervisor)
        with self.assertRaises(ConflictError):
            approve_request(workflow, actor=self.supervisor)

    def test_rejection_records_reason(self):
        workflow = self._submit()
        rejected = reject_request(
            workflow, actor=self.supervisor, reason="Dates incorrectes"
        )
        self.assertEqual(rejected.status, WorkflowRequest.Status.REJECTED)
        self.assertEqual(rejected.decision_reason, "Dates incorrectes")

    def test_author_can_cancel_own_request(self):
        workflow = self._submit()
        cancelled = cancel_request(workflow, actor=self.teacher)
        self.assertEqual(cancelled.status, WorkflowRequest.Status.CANCELLED)

    def test_other_user_cannot_cancel(self):
        from django.contrib.auth import get_user_model

        intruder = get_user_model().objects.create_user(
            matricule="ETU800", password="MotDePasse!2026", first_name="I", last_name="X"
        )
        workflow = self._submit()
        with self.assertRaises(PermissionDeniedError):
            cancel_request(workflow, actor=intruder)



class WorkflowDecisionScopeTests(TestCase):
    """Portée de décision déclarée par le module propriétaire de la cible."""

    def setUp(self):
        from django.contrib.auth import get_user_model

        from academic_structure.models import Department, Faculty
        from authorization.services import assign_role

        User = get_user_model()
        self.faculty = Faculty.objects.create(code="FSC", name="Sciences")
        self.other_faculty = Faculty.objects.create(code="FLE", name="Lettres")
        self.department = Department.objects.create(faculty=self.faculty, code="INF", name="Info")
        self.author = User.objects.create_user(matricule="AUT801", password=None)
        self.inside = User.objects.create_user(matricule="N2I801", password=None)
        self.outside = User.objects.create_user(matricule="N2O801", password=None)
        self.rector = User.objects.create_user(matricule="N3G801", password=None)
        assign_role(self.inside, "N2", actor=None, faculty=self.faculty)
        assign_role(self.outside, "N2", actor=None, faculty=self.other_faculty)
        assign_role(self.rector, "N3", actor=None)
        self.request_type = WorkflowRequest.Type.MODULE_CREATION
        self.addCleanup(register_scope_resolver, self.request_type, None)

    def _submit(self):
        return submit_request(actor=self.author, request_type=self.request_type, title="Module")

    def test_without_declared_scope_role_alone_is_checked(self):
        workflow = self._submit()
        self.assertTrue(can_decide(self.outside, workflow))

    def test_declared_scope_refuses_approver_from_another_faculty(self):
        register_scope_resolver(self.request_type, lambda workflow: {"department": self.department})
        workflow = self._submit()
        self.assertFalse(can_decide(self.outside, workflow))
        with self.assertRaises(PermissionDeniedError):
            approve_request(workflow, actor=self.outside)
        workflow.refresh_from_db()
        self.assertTrue(workflow.is_open)
        self.assertTrue(can_decide(self.rector, workflow))
        approved = approve_request(workflow, actor=self.inside)
        self.assertEqual(approved.status, WorkflowRequest.Status.APPROVED)

    def test_unresolvable_target_keeps_only_global_approvers(self):
        register_scope_resolver(self.request_type, lambda workflow: None)
        workflow = self._submit()
        self.assertFalse(can_decide(self.inside, workflow))
        self.assertTrue(can_decide(self.rector, workflow))


class WorkflowAPITests(P1APITestCase):
    def setUp(self):
        self.teacher = self.make_user("ENS810", roles=("A2",))
        self.supervisor = self.make_user("SUP810", roles=("N2",))
        self.other_teacher = self.make_user("ENS811", roles=("A2",))

    def test_submit_then_approve(self):
        self.authenticate(self.teacher)
        response = self.client.post(
            "/api/v1/workflows/",
            {
                "request_type": "resource_publication",
                "title": "Publication des ressources S1",
                "payload": {"module": "GL-UE1-ALGO"},
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        workflow_id = response.json()["id"]
        self.assertEqual(response.json()["status"], "submitted")

        self.authenticate(self.supervisor)
        response = self.client.post(
            f"/api/v1/workflows/{workflow_id}/approve/",
            {"reason": "Validé"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "approved")

    def test_reject_requires_reason(self):
        self.authenticate(self.teacher)
        response = self.client.post(
            "/api/v1/workflows/",
            {"request_type": "resource_publication", "title": "Test"},
            format="json",
        )
        workflow_id = response.json()["id"]
        self.authenticate(self.supervisor)
        response = self.client.post(
            f"/api/v1/workflows/{workflow_id}/reject/", {}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_students_only_see_their_own_requests(self):
        self.authenticate(self.teacher)
        self.client.post(
            "/api/v1/workflows/",
            {"request_type": "other", "title": "Demande A"},
            format="json",
        )
        self.authenticate(self.other_teacher)
        self.client.post(
            "/api/v1/workflows/",
            {"request_type": "other", "title": "Demande B"},
            format="json",
        )
        self.authenticate(self.teacher)
        response = self.client.get("/api/v1/workflows/")
        titles = [item["title"] for item in response.json()["results"]]
        self.assertEqual(titles, ["Demande A"])

    def test_supervisor_sees_all_requests(self):
        self.authenticate(self.teacher)
        self.client.post(
            "/api/v1/workflows/",
            {"request_type": "module_creation", "title": "Nouveau module"},
            format="json",
        )
        self.authenticate(self.supervisor)
        response = self.client.get("/api/v1/workflows/")
        self.assertEqual(response.json()["count"], 1)
        self.assertTrue(response.json()["results"][0]["can_decide"])

    def test_role_without_authority_on_type_cannot_decide(self):
        """Un N2 voit la demande mais ne peut pas statuer sur une inscription.

        Les demandes de type ``registration`` relèvent du seul rectorat (N3).
        """
        self.authenticate(self.teacher)
        response = self.client.post(
            "/api/v1/workflows/",
            {"request_type": "registration", "title": "Création de compte"},
            format="json",
        )
        workflow_id = response.json()["id"]

        self.authenticate(self.supervisor)
        response = self.client.post(
            f"/api/v1/workflows/{workflow_id}/approve/", {}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_request_outside_visibility_returns_not_found(self):
        """Un enseignant ne voit pas la demande d'un autre : 404, pas 403."""
        self.authenticate(self.teacher)
        response = self.client.post(
            "/api/v1/workflows/",
            {"request_type": "module_creation", "title": "Module"},
            format="json",
        )
        workflow_id = response.json()["id"]
        self.authenticate(self.other_teacher)
        response = self.client.post(
            f"/api/v1/workflows/{workflow_id}/approve/", {}, format="json"
        )
        self.assertEqual(response.status_code, 404)
