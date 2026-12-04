"""Scénario transverse : de l'amorçage N3 à la décision de workflow.

Ce test vérifie que les briques P1 fonctionnent **ensemble** : API
d'administration, structure académique, attribution de rôles, provisionnement
PROGRES, workflow, audit et notifications.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model

from core.testing import P1APITestCase

User = get_user_model()


class P1EndToEndTests(P1APITestCase):
    def setUp(self):
        # Le tout premier compte N3 est amorcé côté système (commande dédiée en
        # production) : aucun client ne peut s'attribuer N3 lui-même.
        self.admin = self.make_user("ADMIN01", roles=("N3",))

    def test_full_p1_flow(self):
        self.authenticate(self.admin)

        # 1. Structure académique
        response = self.client.post(
            "/api/v1/faculties/", {"code": "FST", "name": "Faculté des Sciences"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        faculty_id = response.json()["id"]

        response = self.client.post(
            "/api/v1/departments/",
            {"faculty": faculty_id, "code": "INFO", "name": "Informatique"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        department_id = response.json()["id"]

        response = self.client.post(
            "/api/v1/programs/",
            {
                "department": department_id,
                "code": "GL",
                "name": "Génie Logiciel",
                "degree": "licence",
                "duration_years": 3,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        program_id = response.json()["id"]

        response = self.client.post(
            "/api/v1/academic-years/",
            {"label": "2025-2026", "start_date": "2025-09-15", "end_date": "2026-07-15"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        year_id = response.json()["id"]

        response = self.client.post(
            "/api/v1/semesters/",
            {"program": program_id, "academic_year": year_id, "number": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        semester_id = response.json()["id"]

        response = self.client.post(
            "/api/v1/teaching-units/",
            {"program": program_id, "semester": semester_id, "code": "UE1", "name": "UE 1"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        unit_id = response.json()["id"]

        response = self.client.post(
            "/api/v1/modules/",
            {"teaching_unit": unit_id, "code": "ALGO", "name": "Algorithmique", "credits": 3},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["full_code"], "GL-UE1-ALGO")

        # 2. Provisionnement PROGRES (simulé)
        response = self.client.post(
            "/api/v1/integrations/progres/sync/",
            {"program_code": "GL"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["created"], 4)
        student = User.objects.get(progres_id="PGR-1001")
        self.assertIn("A1", student.role_codes)

        # 3. L'administration enregistre un enseignant (rôle A2)
        response = self.client.post(
            "/api/v1/auth/users/",
            {
                "matricule": "ENS001",
                "first_name": "Nadia",
                "last_name": "Ferchichi",
                "password": self.password,
                "role_codes": ["A2"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        teacher_id = response.json()["id"]

        # 4. L'enseignant reçoit aussi une portée département (N1)
        response = self.client.post(
            "/api/v1/role-grants/",
            {
                "user": teacher_id,
                "role_code": "N1",
                "department": department_id,
                "reason": "Responsable du département Informatique",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["scope_type"], "department")

        # 5. L'enseignant soumet une demande de création de module
        teacher = User.objects.get(pk=teacher_id)
        self.authenticate(teacher)
        response = self.client.post(
            "/api/v1/workflows/",
            {
                "request_type": "module_creation",
                "title": "Création du module Base de données",
                "payload": {"program": "GL", "code": "BDD"},
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        workflow_id = response.json()["id"]

        # 6. Le rectorat approuve
        self.authenticate(self.admin)
        response = self.client.post(
            f"/api/v1/workflows/{workflow_id}/approve/",
            {"reason": "Maquette validée"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "approved")

        # 7. L'enseignant est notifié de la décision
        self.authenticate(teacher)
        response = self.client.get("/api/v1/notifications/")
        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.json()["results"]]
        self.assertIn("Demande approuvée", titles)

        # 8. Les actions sensibles sont auditées
        self.authenticate(self.admin)
        response = self.client.get("/api/v1/audit/events/")
        self.assertEqual(response.status_code, 200)
        actions = {item["action"] for item in response.json()["results"]}
        self.assertIn("role.assigned", actions)
        self.assertIn("integration.sync", actions)
        self.assertIn("workflow.submitted", actions)
        self.assertIn("workflow.approved", actions)

    def test_student_cannot_reach_audit_or_roles_api(self):
        student = self.make_user("ETU999", roles=("A1",))
        self.authenticate(student)

        self.assertEqual(self.client.get("/api/v1/audit/events/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/integrations/logs/").status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/v1/role-grants/", {"user": student.pk, "role_code": "N3"}, format="json"
            ).status_code,
            403,
        )
        # Le catalogue des rôles reste consultable (lecture seule).
        self.assertEqual(self.client.get("/api/v1/roles/").status_code, 200)
