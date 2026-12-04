"""Publication (circuit de validation P1), verrouillage et corrections."""
from __future__ import annotations

from academic_structure.models import Faculty
from audit.models import AuditEvent
from notifications.models import Notification
from schedule.models import ScheduleSession, TimetablePublication
from workflows.models import WorkflowRequest

from .base import API, ScheduleTestCase


class PublicationTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.s1 = self.create_id()
        self.s2 = self.create_id(module=self.module_bd.pk, teacher=self.teacher2.pk, start_time="10:00", end_time="11:30")

    def request_pub(self, user=None, expect=201):
        response = self.as_user(user or self.n1).post(f"{API}/publications/", {"semester": self.semester.pk}, format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def test_request_creates_p1_workflow(self):
        response = self.request_pub()
        workflow = WorkflowRequest.objects.get(pk=response.data["workflow"])
        self.assertEqual(workflow.request_type, "schedule_publication")
        self.assertEqual(workflow.status, "submitted")
        self.assertEqual(response.data["session_count"], 2)
        self.request_pub(expect=409)  # une seule demande en attente

    def test_request_rules(self):
        self.request_pub(user=self.teacher, expect=403)
        self.request_pub(user=self.n1_math, expect=403)
        empty = self.as_user(self.n1).post(f"{API}/publications/", {"semester": self.semester3.pk}, format="json")
        self.assertEqual(empty.status_code, 400)

    def test_n1_cannot_approve(self):
        pub = self.request_pub().data["id"]
        self.assertEqual(self.as_user(self.n1).post(f"{API}/publications/{pub}/approve/", {}, format="json").status_code, 403)
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 0)

    def test_approval_publishes_locks_and_notifies_once(self):
        pub = self.request_pub().data["id"]
        Notification.objects.all().delete()
        response = self.as_user(self.n2).post(f"{API}/publications/{pub}/approve/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "PUBLISHED")
        self.assertEqual(response.data["published_count"], 2)
        self.assertTrue(all(s.is_locked for s in ScheduleSession.objects.all()))
        published = Notification.objects.filter(title="Emploi du temps publie")
        self.assertEqual(
            set(published.values_list("recipient_id", flat=True)),
            {self.student1.pk, self.student2.pk, self.teacher.pk, self.teacher2.pk},
        )
        self.assertEqual(published.count(), 4)  # une seule notification par personne
        self.assertEqual(
            self.as_user(self.n2).post(f"{API}/publications/{pub}/approve/", {}, format="json").status_code, 409
        )
        self.assertTrue(AuditEvent.objects.filter(action="schedule.publication_approved").exists())

    def test_approval_through_the_p1_workflow_endpoint_also_publishes(self):
        pub = self.request_pub().data
        response = self.as_user(self.n3).post(f"/api/v1/workflows/{pub['workflow']}/approve/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(TimetablePublication.objects.get(pk=pub["id"]).status, "PUBLISHED")
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 2)

    def test_p1_workflow_endpoint_enforces_faculty_scope(self):
        """Faille corrigee : l'endpoint generique P1 ne verifiait que le role."""
        other_faculty = Faculty.objects.create(code="FLE", name="Lettres")
        foreign_n2 = self.user("N2FLE", "N2", "Autre Faculte", faculty=other_faculty)
        pub = self.request_pub().data
        url = f"/api/v1/workflows/{pub['workflow']}/approve/"

        listed = self.as_user(foreign_n2).get(f"/api/v1/workflows/{pub['workflow']}/")
        self.assertEqual(listed.status_code, 200)
        self.assertFalse(listed.json()["can_decide"])
        refused = self.as_user(foreign_n2).post(url, {}, format="json")
        self.assertEqual(refused.status_code, 403, refused.data)
        rejected = self.as_user(foreign_n2).post(
            f"/api/v1/workflows/{pub['workflow']}/reject/", {"reason": "Non"}, format="json"
        )
        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(TimetablePublication.objects.get(pk=pub["id"]).status, "PENDING")
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 0)

        approved = self.as_user(self.n2).post(url, {}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(TimetablePublication.objects.get(pk=pub["id"]).status, "PUBLISHED")

    def test_rejection_requires_reason(self):
        pub = self.request_pub().data["id"]
        client = self.as_user(self.n2)
        self.assertEqual(client.post(f"{API}/publications/{pub}/reject/", {}, format="json").status_code, 400)
        response = client.post(f"{API}/publications/{pub}/reject/", {"reason": "Salle B202 en travaux"}, format="json")
        self.assertEqual(response.data["status"], "REJECTED")
        self.assertEqual(ScheduleSession.objects.filter(status="DRAFT").count(), 2)
        self.request_pub()  # une nouvelle demande est possible

    def test_sessions_under_review_are_frozen_and_later_drafts_excluded(self):
        pub = self.request_pub().data["id"]
        client = self.as_user(self.n1)
        self.assertEqual(client.patch(f"{API}/sessions/{self.s1}/", {"notes": "x"}, format="json").status_code, 409)
        self.assertEqual(client.delete(f"{API}/sessions/{self.s1}/").status_code, 409)
        late = self.create_id(start_time="15:00", end_time="16:00")
        self.as_user(self.n2).post(f"{API}/publications/{pub}/approve/", {}, format="json")
        self.assertEqual(ScheduleSession.objects.get(pk=late).status, "DRAFT")

    def test_cancel_pending_request(self):
        pub = self.request_pub().data["id"]
        response = self.as_user(self.n1).post(f"{API}/publications/{pub}/cancel/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "CANCELLED")


class LockingTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.session_id = self.published_id()

    def test_n1_cannot_modify_a_published_session(self):
        response = self.as_user(self.n1).patch(f"{API}/sessions/{self.session_id}/", {"room": self.room2.pk}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_n2_correction_requires_reason_and_is_traced_and_notified(self):
        client = self.as_user(self.n2)
        self.assertEqual(
            client.patch(f"{API}/sessions/{self.session_id}/", {"room": self.room2.pk}, format="json").status_code, 400
        )
        Notification.objects.all().delete()
        response = client.patch(
            f"{API}/sessions/{self.session_id}/",
            {"room": self.room2.pk, "teacher": self.teacher2.pk, "change_reason": "Salle indisponible"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "PUBLISHED")
        event = AuditEvent.objects.filter(action="schedule.session_corrected").latest("pk")
        self.assertEqual(event.reason, "Salle indisponible")
        recipients = set(Notification.objects.filter(title="Seance modifiee").values_list("recipient_id", flat=True))
        # Ancien et nouvel enseignant, et la promotion.
        self.assertEqual(recipients, {self.teacher.pk, self.teacher2.pk, self.student1.pk, self.student2.pk})

    def test_correction_cannot_create_a_conflict(self):
        other = self.create_id(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk,
                               start_time="10:00", end_time="11:00")
        response = self.as_user(self.n2).patch(
            f"{API}/sessions/{self.session_id}/",
            {"start_time": "10:30", "end_time": "11:30", "change_reason": "Decalage"},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertTrue(ScheduleSession.objects.filter(pk=other).exists())
