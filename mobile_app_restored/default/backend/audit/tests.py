"""Tests du journal d'audit."""

from __future__ import annotations

from django.test import TestCase

from audit.constants import AuditAction
from audit.models import AuditEvent, AuditImmutabilityError
from audit.services import log_event
from core.testing import P1APITestCase


class AuditServiceTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        self.user = get_user_model().objects.create_user(
            matricule="AUD001",
            password="MotDePasse!2026",
            first_name="Audit",
            last_name="Test",
        )

    def test_event_records_actor_action_and_target(self):
        event = log_event(
            action=AuditAction.USER_UPDATED,
            actor=self.user,
            target=self.user,
            before={"is_active": True},
            after={"is_active": False},
            reason="Test",
        )
        self.assertEqual(event.action, "user.updated")
        self.assertEqual(event.actor, self.user)
        self.assertEqual(event.actor_matricule, "AUD001")
        self.assertEqual(event.target_type, "authentication.user")
        self.assertEqual(event.before, {"is_active": True})

    def test_event_is_immutable(self):
        event = log_event(action=AuditAction.USER_UPDATED, actor=self.user)
        event.reason = "modification interdite"
        with self.assertRaises(AuditImmutabilityError):
            event.save()
        with self.assertRaises(AuditImmutabilityError):
            event.delete()

    def test_bulk_update_and_delete_are_blocked(self):
        log_event(action=AuditAction.USER_UPDATED, actor=self.user)
        with self.assertRaises(AuditImmutabilityError):
            AuditEvent.objects.all().update(reason="x")
        with self.assertRaises(AuditImmutabilityError):
            AuditEvent.objects.all().delete()

    def test_sensitive_values_are_redacted(self):
        event = log_event(
            action=AuditAction.AUTH_LOGIN,
            actor=self.user,
            metadata={
                "password": "secret-en-clair",
                "api_key": "abc",
                "nested": {"token": "xyz", "safe": "ok"},
                "matricule": "AUD001",
            },
        )
        self.assertEqual(event.metadata["password"], "***")
        self.assertEqual(event.metadata["api_key"], "***")
        self.assertEqual(event.metadata["nested"]["token"], "***")
        self.assertEqual(event.metadata["nested"]["safe"], "ok")
        self.assertEqual(event.metadata["matricule"], "AUD001")

    def test_no_password_is_stored_when_snapshotting_a_user(self):
        from audit.services import snapshot

        data = snapshot(self.user)
        self.assertNotIn("secret-en-clair", str(data))
        self.assertEqual(data["password"], "***")


class AuditAPITests(P1APITestCase):
    def setUp(self):
        self.supervisor = self.make_user("SUP001", roles=("N2",))
        self.teacher = self.make_user("ENS700", roles=("A2",))
        log_event(action=AuditAction.ROLE_ASSIGNED, actor=self.supervisor)

    def test_n2_can_read_audit(self):
        self.authenticate(self.supervisor)
        response = self.client.get("/api/v1/audit/events/")
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.json()["count"], 1)

    def test_teacher_cannot_read_audit(self):
        self.authenticate(self.teacher)
        response = self.client.get("/api/v1/audit/events/")
        self.assertEqual(response.status_code, 403)

    def test_audit_write_is_refused(self):
        """Aucune écriture n'est possible, même pour un superviseur N2.

        Le refus vient de la permission (403) : un événement d'audit ne
        s'écrit que via ``audit.services.log_event``.
        """
        self.authenticate(self.supervisor)
        response = self.client.post(
            "/api/v1/audit/events/", {"action": "forged"}, format="json"
        )
        self.assertIn(response.status_code, (403, 405))
        self.assertEqual(AuditEvent.objects.filter(action="forged").count(), 0)

    def test_events_can_be_filtered_by_action(self):
        log_event(action=AuditAction.WORKFLOW_APPROVED, actor=self.supervisor)
        self.authenticate(self.supervisor)
        response = self.client.get("/api/v1/audit/events/?action=workflow.approved")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["action"], "workflow.approved")
