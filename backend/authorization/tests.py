"""Tests d'autorisation : rôles, portées, combinaisons, restrictions."""

from __future__ import annotations

from datetime import date

from django.test import TestCase

from academic_structure.models import Department, Faculty
from audit.constants import AuditAction
from audit.models import AuditEvent
from authorization.models import Role, UserRole
from authorization.services import (
    active_grants,
    assign_role,
    ensure_default_roles,
    has_any_role,
    permissions_for,
    revoke_role,
    role_codes_for,
)
from core.exceptions import PermissionDeniedError
from core.testing import P1APITestCase

from .models import Role as RoleModel


class RoleReferenceTests(TestCase):
    def test_six_roles_are_seeded_by_migration(self):
        self.assertEqual(
            set(RoleModel.objects.values_list("code", flat=True)),
            {"A1", "A2", "A3", "N1", "N2", "N3"},
        )

    def test_ensure_default_roles_is_idempotent(self):
        before = RoleModel.objects.count()
        ensure_default_roles()
        ensure_default_roles()
        self.assertEqual(RoleModel.objects.count(), before)

    def test_no_n4_role_exists(self):
        self.assertNotIn("N4", Role.Code.values)


class RoleAssignmentTests(TestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(code="FST", name="Faculté des Sciences")
        self.other_faculty = Faculty.objects.create(code="FSEG", name="Faculté d'Économie")
        self.department = Department.objects.create(
            faculty=self.faculty, code="INFO", name="Informatique"
        )
        self.teacher = self._make_user("ENS010")
        self.top = self._make_user("ADM010")

    def _make_user(self, matricule):
        from django.contrib.auth import get_user_model

        return get_user_model().objects.create_user(
            matricule=matricule,
            password="MotDePasse!2026",
            first_name="Test",
            last_name=matricule,
        )

    def test_multi_role_user_keeps_all_roles(self):
        assign_role(self.teacher, "A2")
        assign_role(self.teacher, "A3")
        self.assertEqual(role_codes_for(self.teacher), {"A2", "A3"})

    def test_scoped_grant_does_not_leak_to_other_faculty(self):
        assign_role(self.teacher, "N1", faculty=self.faculty)
        self.assertTrue(has_any_role(self.teacher, ("N1",), faculty=self.faculty))
        self.assertFalse(has_any_role(self.teacher, ("N1",), faculty=self.other_faculty))
        # Une attribution de faculté couvre ses départements.
        self.assertTrue(has_any_role(self.teacher, ("N1",), department=self.department))

    def test_global_grant_covers_every_scope(self):
        assign_role(self.teacher, "N2")
        self.assertTrue(has_any_role(self.teacher, ("N2",), faculty=self.other_faculty))

    def test_role_assignment_requires_top_authority(self):
        with self.assertRaises(PermissionDeniedError):
            assign_role(self.teacher, "A1", actor=self.teacher)

    def test_non_authority_cannot_revoke(self):
        grant, _ = assign_role(self.teacher, "A2")
        with self.assertRaises(PermissionDeniedError):
            revoke_role(grant, actor=self.teacher)

    def test_duplicate_global_grant_is_idempotent(self):
        first, created_first = assign_role(self.teacher, "A2")
        second, created_second = assign_role(self.teacher, "A2")
        self.assertTrue(created_first)
        self.assertFalse(created_second)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            UserRole.objects.filter(user=self.teacher, role__code="A2").count(), 1
        )

    def test_revoked_grant_is_inactive_and_audited(self):
        grant, _ = assign_role(self.teacher, "A2")
        revoke_role(grant, actor=None)
        grant.refresh_from_db()
        self.assertFalse(grant.is_active)
        self.assertFalse(has_any_role(self.teacher, ("A2",)))
        self.assertTrue(
            AuditEvent.objects.filter(action=AuditAction.ROLE_REVOKED).exists()
        )

    def test_assignment_creates_notification_for_target(self):
        from notifications.models import Notification

        assign_role(self.teacher, "A2", actor=None)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.teacher, category="autorisation"
            ).exists()
        )

    def test_expired_grant_is_not_effective(self):
        from django.utils import timezone
        from datetime import timedelta

        grant, _ = assign_role(self.teacher, "A3")
        grant.expires_at = timezone.now() + timedelta(days=1)
        grant.save(update_fields=["expires_at"])
        self.assertTrue(has_any_role(self.teacher, ("A3",)))
        self.assertFalse(
            has_any_role(self.teacher, ("A3",), at=timezone.now() + timedelta(days=2))
        )

    def test_permissions_for_only_counts_active_roles(self):
        grant, _ = assign_role(self.teacher, "A2")
        self.assertEqual(permissions_for(self.teacher), set())
        revoke_role(grant, actor=None)
        self.assertEqual(permissions_for(self.teacher), set())

    def test_active_grants_excludes_inactive(self):
        grant, _ = assign_role(self.teacher, "A2")
        revoke_role(grant, actor=None)
        self.assertEqual(list(active_grants(self.teacher)), [])


class RoleAPITests(P1APITestCase):
    def setUp(self):
        self.faculty = Faculty.objects.create(code="FST", name="Faculté")
        self.admin = self.make_user("ADM020", roles=("N3",))
        self.teacher = self.make_user("ENS020", roles=("A2",))
        self.student = self.make_user("ETU020", roles=("A1",))

    def test_roles_catalogue_is_readable(self):
        self.authenticate(self.student)
        response = self.client.get("/api/v1/roles/")
        self.assertEqual(response.status_code, 200)
        codes = {item["code"] for item in response.json()}
        self.assertEqual(codes, {"A1", "A2", "A3", "N1", "N2", "N3"})

    def test_top_authority_assigns_scoped_role(self):
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/v1/role-grants/",
            {
                "user": self.teacher.pk,
                "role_code": "N1",
                "faculty": self.faculty.pk,
                "reason": "Responsable de département",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        payload = response.json()
        self.assertEqual(payload["role"]["code"], "N1")
        self.assertEqual(payload["scope_type"], "faculty")
        self.assertTrue(payload["created"])

    def test_teacher_cannot_assign_role(self):
        self.authenticate(self.teacher)
        response = self.client.post(
            "/api/v1/role-grants/",
            {"user": self.student.pk, "role_code": "N3"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_student_sees_only_own_grants(self):
        assign_role(self.teacher, "N2")
        self.authenticate(self.student)
        response = self.client.get("/api/v1/role-grants/")
        self.assertEqual(response.status_code, 200)
        results = response.json()["results"]
        self.assertTrue(all(item["user"]["id"] == self.student.pk for item in results))

    def test_revoke_via_api(self):
        grant, _ = assign_role(self.teacher, "A3")
        self.authenticate(self.admin)
        response = self.client.delete(f"/api/v1/role-grants/{grant.pk}/")
        self.assertEqual(response.status_code, 204)
        grant.refresh_from_db()
        self.assertFalse(grant.is_active)

    def test_invalid_scope_is_rejected(self):
        other_faculty = Faculty.objects.create(code="FSEG", name="Autre")
        department = Department.objects.create(
            faculty=other_faculty, code="ECO", name="Économie"
        )
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/v1/role-grants/",
            {
                "user": self.teacher.pk,
                "role_code": "N1",
                "faculty": self.faculty.pk,
                "department": department.pk,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_unknown_role_code_is_rejected(self):
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/v1/role-grants/",
            {"user": self.teacher.pk, "role_code": "N4"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
