"""Tests des intégrations simulées PROGRES / R13."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.exceptions import IntegrationError
from core.testing import P1APITestCase
from integrations.models import IntegrationLog
from integrations.progres.client import parse_student
from integrations.services import get_client
from integrations.sync import sync_students_from_progres

User = get_user_model()


class ProgresClientTests(TestCase):
    def test_list_students_uses_mock_and_logs_success(self):
        client = get_client("progres")
        data = client.list_students(page=1)
        self.assertTrue(data["items"])
        self.assertEqual(data["page"], 1)
        log = IntegrationLog.objects.get()
        self.assertEqual(log.provider, "progres")
        self.assertEqual(log.operation, "students.list")
        self.assertEqual(log.status, "success")
        self.assertEqual(log.http_status, 200)

    def test_program_filter_is_applied(self):
        data = get_client("progres").list_students(program_code="GL")
        self.assertTrue(all(item["program_code"] == "GL" for item in data["items"]))

    def test_unknown_operation_raises_and_logs_failure(self):
        with self.assertRaises(IntegrationError):
            get_client("progres").call("students.unknown", {})
        log = IntegrationLog.objects.get()
        self.assertEqual(log.status, "failure")
        self.assertEqual(log.error_code, "not_found")

    def test_parse_student_rejects_incomplete_record(self):
        with self.assertRaises(IntegrationError) as ctx:
            parse_student({"progres_id": "PGR-X", "matricule": "1"})
        self.assertIn("missing_fields", ctx.exception.details)

    def test_parse_student_normalizes_matricule(self):
        parsed = parse_student(
            {
                "progres_id": "PGR-9",
                "matricule": " 2025 0009 ",
                "first_name": " A ",
                "last_name": "B",
            }
        )
        self.assertEqual(parsed["matricule"], "20250009")
        self.assertEqual(parsed["first_name"], "A")

    def test_r13_push_event_is_acknowledged(self):
        response = get_client("r13").push_event("module.published", {"module": "GL-UE1-ALGO"})
        self.assertTrue(response["acknowledged"])
        self.assertTrue(response["event_id"].startswith("R13-"))

    def test_r13_rejects_empty_event_type(self):
        from core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            get_client("r13").push_event("", {})


class ProgresSyncTests(TestCase):
    def test_first_sync_creates_students_with_student_role(self):
        counters = sync_students_from_progres()
        self.assertEqual(counters["created"], 6)
        self.assertEqual(counters["failed"], 0)
        student = User.objects.get(progres_id="PGR-1001")
        self.assertEqual(student.matricule, "20250001")
        self.assertEqual(student.source, User.Source.PROGRES)
        self.assertFalse(student.has_usable_password())
        self.assertIn("A1", student.role_codes)

    def test_second_sync_is_idempotent(self):
        sync_students_from_progres()
        counters = sync_students_from_progres()
        self.assertEqual(counters["created"], 0)
        self.assertEqual(counters["unchanged"], 6)
        self.assertEqual(User.objects.filter(source=User.Source.PROGRES).count(), 6)

    def test_sync_updates_changed_identity_fields(self):
        sync_students_from_progres()
        student = User.objects.get(progres_id="PGR-1002")
        student.last_name = "AncienNom"
        student.save(update_fields=["last_name"])
        counters = sync_students_from_progres()
        self.assertGreaterEqual(counters["updated"], 1)
        student.refresh_from_db()
        self.assertEqual(student.last_name, "Trabelsi")

    def test_sync_reports_matricule_conflict(self):
        User.objects.create_user(
            matricule="20250001",
            password="MotDePasse!2026",
            first_name="Manuel",
            last_name="Compte",
        )
        counters = sync_students_from_progres()
        self.assertEqual(counters["failed"], 1)
        self.assertEqual(len(counters["errors"]), 1)
        self.assertEqual(counters["created"], 5)

    def test_sync_is_limited_to_a_program(self):
        counters = sync_students_from_progres(program_code="GL")
        self.assertEqual(counters["created"], 4)

    def test_dry_run_creates_nothing(self):
        counters = sync_students_from_progres(dry_run=True)
        self.assertEqual(counters["created"], 0)
        self.assertEqual(User.objects.filter(source=User.Source.PROGRES).count(), 0)


class IntegrationAPITests(P1APITestCase):
    def setUp(self):
        self.admin = self.make_user("ADM900", roles=("N3",))
        self.supervisor = self.make_user("SUP900", roles=("N2",))
        self.student = self.make_user("ETU900", roles=("A1",))

    def test_top_authority_triggers_sync(self):
        self.authenticate(self.admin)
        response = self.client.post("/api/v1/integrations/progres/sync/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["created"], 6)

    def test_student_cannot_trigger_sync(self):
        self.authenticate(self.student)
        response = self.client.post("/api/v1/integrations/progres/sync/", {}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_health_reports_mock_providers(self):
        self.authenticate(self.student)
        response = self.client.get("/api/v1/integrations/health/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["healthy"])
        self.assertEqual(payload["mode"], "mock")
        self.assertTrue(payload["providers"]["progres"]["ok"])
        self.assertTrue(payload["providers"]["r13"]["ok"])

    def test_logs_are_restricted_to_supervision(self):
        get_client("progres").health()
        self.authenticate(self.supervisor)
        self.assertEqual(self.client.get("/api/v1/integrations/logs/").status_code, 200)
        self.authenticate(self.student)
        self.assertEqual(self.client.get("/api/v1/integrations/logs/").status_code, 403)
