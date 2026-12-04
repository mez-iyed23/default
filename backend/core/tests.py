"""Tests du socle commun : santé, erreurs, identifiant de requête."""

from __future__ import annotations

from django.test import TestCase
from rest_framework.test import APIClient

__all__ = ["HealthAndErrorTests"]


class HealthAndErrorTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_reports_database(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["checks"]["database"]["ok"])
        self.assertIn("version", payload)

    def test_unauthenticated_error_uses_standard_envelope(self):
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 401)
        error = response.json()["error"]
        self.assertEqual(error["code"], "not_authenticated")
        self.assertTrue(error["request_id"])
        self.assertIn("message", error)

    def test_request_id_is_echoed(self):
        response = self.client.get("/api/v1/health/", HTTP_X_REQUEST_ID="abc123")
        self.assertEqual(response["X-Request-ID"], "abc123")

    def test_request_id_is_generated_when_absent(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(len(response["X-Request-ID"]), 32)

    def test_request_id_is_sanitized(self):
        response = self.client.get("/api/v1/health/", HTTP_X_REQUEST_ID="bad id;drop")
        self.assertNotIn(";", response["X-Request-ID"])
        self.assertNotIn(" ", response["X-Request-ID"])

    def test_unknown_api_route_returns_404(self):
        response = self.client.get("/api/v1/does-not-exist/")
        self.assertEqual(response.status_code, 404)
