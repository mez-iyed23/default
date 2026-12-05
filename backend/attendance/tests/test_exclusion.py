from attendance.constants import ExclusionStatus
from attendance.models import ExclusionCase
from attendance.tests.base import API, BaseAttendanceTest
from notifications.models import Notification


class ExclusionWorkflowTests(BaseAttendanceTest):
    def setUp(self):
        super().setUp()
        self.absences_for(self.student1, 3)

    def propose(self, user=None, **overrides):
        payload = {
            "student_id": self.student1.pk,
            "module_id": self.module.pk,
            "reason": "Trois absences non justifiees sur le module.",
            "group_label": self.group_label,
        }
        payload.update(overrides)
        self.client.force_authenticate(user or self.n1)
        return self.client.post(f"{API}/exclusions/", payload, format="json")

    def test_n1_previews_the_real_attendance_history_before_forwarding(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(
            f"{API}/exclusions/preview/",
            {"student_id": self.student1.pk, "module_id": self.module.pk},
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["student"]["id"], self.student1.pk)
        self.assertEqual(response.data["module"]["id"], self.module.pk)
        self.assertEqual(response.data["summary"]["unjustified_count"], 3)
        self.assertEqual(len(response.data["history"]), 3)
        first = response.data["history"][0]
        self.assertIn("date", first)
        self.assertIn("slot", first)
        self.assertIn("absence_state_label", first)

    def test_preview_is_reserved_to_the_department(self):
        for user in (self.student1, self.teacher, self.n2):
            self.client.force_authenticate(user)
            response = self.client.get(
                f"{API}/exclusions/preview/",
                {"student_id": self.student1.pk, "module_id": self.module.pk},
            )
            self.assertEqual(response.status_code, 403, user)

    def test_forwarding_notifies_the_dean_and_exposes_history(self):
        Notification.objects.all().delete()
        response = self.propose()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.n2, title="Dossier d'exclusion transmis"
            ).exists()
        )
        self.assertEqual(len(response.data["attendance_history"]), 3)
        self.assertEqual(response.data["proposed_by_name"], self.n1.nom_complet)

    def test_n1_proposes_exclusion_with_attendance_snapshot(self):
        response = self.propose()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], ExclusionStatus.PROPOSED)
        self.assertTrue(response.data["reference"].startswith("EXC-"))
        self.assertEqual(len(response.data["verification_token"]), 32)
        self.assertEqual(response.data["unjustified_count"], 3)
        self.assertEqual(response.data["total_sessions"], 3)
        self.assertEqual(response.data["proposed_by"], self.n1.pk)
        self.assertEqual(response.data["module"], self.module.pk)
        self.assertEqual(ExclusionCase.objects.count(), 1)

    def test_proposal_requires_existing_absences(self):
        response = self.propose(student_id=self.student2.pk, module_id=999)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ExclusionCase.objects.count(), 0)

    def test_duplicate_open_proposal_is_rejected(self):
        self.assertEqual(self.propose().status_code, 201)
        duplicate = self.propose()
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(ExclusionCase.objects.count(), 1)

    def test_only_department_can_propose(self):
        self.assertEqual(self.propose(user=self.teacher).status_code, 403)
        self.assertEqual(self.propose(user=self.student1).status_code, 403)
        self.assertEqual(ExclusionCase.objects.count(), 0)

    def test_n2_confirms_and_notifies_student_and_department(self):
        case_id = self.propose().data["id"]
        Notification.objects.all().delete()

        self.client.force_authenticate(self.n2)
        response = self.client.post(
            f"{API}/exclusions/{case_id}/decision/",
            {"action": "CONFIRM", "reason": "Seuil reglementaire atteint"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], ExclusionStatus.CONFIRMED)
        self.assertEqual(response.data["decided_by"], self.n2.pk)
        self.assertIsNotNone(response.data["decided_at"])

        recipients = set(Notification.objects.values_list("recipient_id", flat=True))
        self.assertIn(self.student1.pk, recipients)
        self.assertIn(self.n1.pk, recipients)

    def test_reject_requires_a_reason(self):
        case_id = self.propose().data["id"]
        self.client.force_authenticate(self.n2)
        response = self.client.post(
            f"{API}/exclusions/{case_id}/decision/",
            {"action": "REJECT"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("reason", response.data["error"]["details"])

    def test_n2_rejects_with_reason(self):
        case_id = self.propose().data["id"]
        self.client.force_authenticate(self.n2)
        response = self.client.post(
            f"{API}/exclusions/{case_id}/decision/",
            {"action": "REJECT", "reason": "Justificatifs en cours d'examen"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], ExclusionStatus.REJECTED)
        self.assertEqual(
            response.data["decision_reason"], "Justificatifs en cours d'examen"
        )

    def test_department_cannot_take_the_faculty_decision(self):
        case_id = self.propose().data["id"]
        self.client.force_authenticate(self.n1)
        response = self.client.post(
            f"{API}/exclusions/{case_id}/decision/",
            {"action": "CONFIRM"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_decision_cannot_be_replayed(self):
        case_id = self.propose().data["id"]
        self.client.force_authenticate(self.n2)
        url = f"{API}/exclusions/{case_id}/decision/"
        self.assertEqual(
            self.client.post(url, {"action": "CONFIRM"}, format="json").status_code, 200
        )
        second = self.client.post(url, {"action": "REJECT", "reason": "x"}, format="json")
        self.assertEqual(second.status_code, 400)

    def test_decision_document_is_a_pdf(self):
        case_id = self.propose().data["id"]
        self.client.force_authenticate(self.n2)
        self.client.post(
            f"{API}/exclusions/{case_id}/decision/",
            {"action": "CONFIRM", "reason": "Confirme"},
            format="json",
        )
        response = self.client.get(f"{API}/exclusions/{case_id}/document/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("EXC-", response["Content-Disposition"])

    def test_document_is_refused_to_unrelated_students(self):
        case_id = self.propose().data["id"]
        self.client.force_authenticate(self.student2)
        self.assertEqual(
            self.client.get(f"{API}/exclusions/{case_id}/document/").status_code, 403
        )

    def test_verification_endpoint_is_public(self):
        case = self.propose().data
        self.client.force_authenticate(None)
        response = self.client.get(
            f"{API}/exclusions/verify/{case['verification_token']}/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["valid"])
        self.assertEqual(response.data["reference"], case["reference"])
        self.assertEqual(response.data["status"], ExclusionStatus.PROPOSED)
        self.assertNotIn(self.student1.get_full_name(), response.data["student"])

        missing = self.client.get(f"{API}/exclusions/verify/inconnu/")
        self.assertEqual(missing.status_code, 404)

    def test_threshold_alerts_never_exclude_automatically(self):
        from attendance.models import AttendanceAlert

        # RG-12 : l'alerte de seuil arrive a la 6e absence comptee (3 + 3).
        self.absences_for(self.student1, 3)
        self.assertTrue(AttendanceAlert.objects.filter(student=self.student1).exists())
        self.assertEqual(ExclusionCase.objects.count(), 0)

    def test_teacher_has_read_only_access_to_cases(self):
        self.propose()
        self.client.force_authenticate(self.teacher)
        listing = self.client.get(f"{API}/exclusions/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 1)
        case_id = listing.data[0]["id"]
        response = self.client.post(
            f"{API}/exclusions/{case_id}/decision/",
            {"action": "CONFIRM"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
