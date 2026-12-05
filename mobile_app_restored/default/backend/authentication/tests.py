"""Tests d'authentification et de gestion des comptes."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token

from audit.constants import AuditAction
from audit.models import AuditEvent
from core.testing import DEFAULT_PASSWORD, P1APITestCase

User = get_user_model()


class UserModelTests(TestCase):
    def test_matricule_is_normalized_and_password_hashed(self):
        user = User.objects.create_user(
            matricule=" ab 123 ", password="MotDePasse!2026", first_name="A", last_name="B"
        )
        self.assertEqual(user.matricule, "AB123")
        self.assertNotEqual(user.password, "MotDePasse!2026")
        self.assertTrue(user.check_password("MotDePasse!2026"))

    def test_get_by_natural_key_is_case_insensitive(self):
        User.objects.create_user(
            matricule="ETU001", password="MotDePasse!2026", first_name="A", last_name="B"
        )
        self.assertEqual(User.objects.get_by_natural_key("etu001").matricule, "ETU001")

    def test_superuser_flags(self):
        admin = User.objects.create_superuser(
            matricule="ROOT", password="MotDePasse!2026", first_name="Root", last_name="Admin"
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)


class LoginTests(P1APITestCase):
    def setUp(self):
        self.user = self.make_user("ETU100", roles=("A1",))

    def test_login_returns_token_and_profile(self):
        response = self.client.post(
            "/api/v1/auth/login/",
            {"matricule": "ETU100", "password": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["token"])
        self.assertEqual(payload["user"]["matricule"], "ETU100")
        self.assertIn("A1", payload["user"]["role_codes"])
        self.assertTrue(
            AuditEvent.objects.filter(action=AuditAction.AUTH_LOGIN).exists()
        )

    def test_login_is_case_insensitive_on_matricule(self):
        response = self.client.post(
            "/api/v1/auth/login/",
            {"matricule": "etu100", "password": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

    def test_login_with_wrong_password_is_rejected(self):
        response = self.client.post(
            "/api/v1/auth/login/",
            {"matricule": "ETU100", "password": "mauvais"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "not_authenticated")
        self.assertTrue(
            AuditEvent.objects.filter(action=AuditAction.AUTH_LOGIN_FAILED).exists()
        )

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        response = self.client.post(
            "/api/v1/auth/login/",
            {"matricule": "ETU100", "password": DEFAULT_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_me_returns_roles_and_permissions(self):
        self.authenticate(self.user)
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["user"]["matricule"], "ETU100")
        self.assertIn("A1", payload["roles"])

    def test_logout_invalidates_token(self):
        token = self.authenticate(self.user)
        response = self.client.post("/api/v1/auth/logout/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Token.objects.filter(key=token.key).exists())


class PasswordChangeTests(P1APITestCase):
    def setUp(self):
        self.user = self.make_user("ETU200", roles=("A1",))

    def test_password_change_rotates_token(self):
        old_token = self.authenticate(self.user)
        response = self.client.post(
            "/api/v1/auth/change-password/",
            {"current_password": DEFAULT_PASSWORD, "new_password": "NouveauMotDePasse!2026"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        new_token = response.json()["token"]
        self.assertNotEqual(new_token, old_token.key)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NouveauMotDePasse!2026"))
        self.assertTrue(
            AuditEvent.objects.filter(action=AuditAction.AUTH_PASSWORD_CHANGED).exists()
        )

    def test_wrong_current_password_is_rejected(self):
        self.authenticate(self.user)
        response = self.client.post(
            "/api/v1/auth/change-password/",
            {"current_password": "faux", "new_password": "NouveauMotDePasse!2026"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_weak_password_is_rejected(self):
        self.authenticate(self.user)
        response = self.client.post(
            "/api/v1/auth/change-password/",
            {"current_password": DEFAULT_PASSWORD, "new_password": "123"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class UserManagementTests(P1APITestCase):
    def setUp(self):
        self.admin = self.make_user("ADMIN01", roles=("N3",))
        self.teacher = self.make_user("ENS001")
        self.student = self.make_user("ETU300", roles=("A1",))

    def test_top_authority_registers_teacher_with_role(self):
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/v1/auth/users/",
            {
                "matricule": "ENS002",
                "first_name": "Nadia",
                "last_name": "Ferchichi",
                "email": "nadia.ferchichi@example.edu",
                "password": "MotDePasse!2026",
                "role_codes": ["A2"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        payload = response.json()
        self.assertEqual(payload["matricule"], "ENS002")
        self.assertIn("A2", payload["role_codes"])
        self.assertTrue(
            AuditEvent.objects.filter(action=AuditAction.USER_CREATED).exists()
        )

    def test_student_cannot_create_user(self):
        self.authenticate(self.student)
        response = self.client.post(
            "/api/v1/auth/users/",
            {
                "matricule": "ENS003",
                "first_name": "X",
                "last_name": "Y",
                "password": "MotDePasse!2026",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_duplicate_matricule_is_rejected(self):
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/v1/auth/users/",
            {
                "matricule": "ENS001",
                "first_name": "Doublon",
                "last_name": "Test",
                "password": "MotDePasse!2026",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_deactivation_keeps_account_and_removes_token(self):
        token = Token.objects.create(user=self.teacher)
        self.authenticate(self.admin)
        response = self.client.delete(f"/api/v1/auth/users/{self.teacher.pk}/")
        self.assertEqual(response.status_code, 204)
        self.teacher.refresh_from_db()
        self.assertFalse(self.teacher.is_active)
        self.assertFalse(Token.objects.filter(key=token.key).exists())

    def test_cannot_deactivate_self(self):
        self.authenticate(self.admin)
        response = self.client.delete(f"/api/v1/auth/users/{self.admin.pk}/")
        self.assertEqual(response.status_code, 400)

    def test_student_cannot_list_users(self):
        self.authenticate(self.student)
        response = self.client.get("/api/v1/auth/users/")
        self.assertEqual(response.status_code, 403)
