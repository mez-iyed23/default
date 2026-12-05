"""Publication (circuit de validation P1), verrouillage et corrections."""
from __future__ import annotations

from datetime import time

from academic_structure.models import Faculty
from audit.models import AuditEvent
from notifications.models import Notification
from schedule.models import ScheduleSession, TimetablePublication
from workflows.models import WorkflowRequest

from .base import API, ScheduleTestCase


def _draft_conflitant(test) -> ScheduleSession:
    """Brouillon créé hors API : il occupe la même salle et le même créneau."""
    return ScheduleSession.objects.create(
        module=test.module_bd,
        program=test.program,
        semester=test.semester,
        academic_year=test.year,
        level=1,
        group_label="",
        teacher=test.teacher2,
        room=test.room,
        session_type="CM",
        date=test.monday,
        start_time=time(8, 0),
        end_time=time(9, 30),
        status="DRAFT",
        created_by=test.n1,
    )


class PublicationConflictTests(ScheduleTestCase):
    """I5 / E-05 : un EDT qui contient un conflit bloquant ne se publie pas."""

    def setUp(self):
        super().setUp()
        self.create_id()  # 08:00-09:30, salle A101

    def _demander(self):
        reponse = self.as_user(self.n1).post(
            f"{API}/publications/", {"semester": self.semester.pk}, format="json"
        )
        self.assertEqual(reponse.status_code, 201, reponse.data)
        return reponse.data["id"]

    def _valider(self, publication_id):
        return self.as_user(self.n3).post(
            f"{API}/publications/{publication_id}/approve/", {}, format="json"
        )

    def test_demande_refusee_si_un_brouillon_est_en_conflit(self):
        _draft_conflitant(self)
        reponse = self.as_user(self.n1).post(
            f"{API}/publications/", {"semester": self.semester.pk}, format="json"
        )
        self.assertEqual(reponse.status_code, 409, reponse.data)
        self.assertFalse(TimetablePublication.objects.exists())
        self.assertFalse(
            WorkflowRequest.objects.filter(request_type="schedule_publication").exists()
        )
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 0)

    def test_conflit_apparu_apres_la_demande_bloque_la_publication(self):
        publication_id = self._demander()
        _draft_conflitant(self)
        validation = self._valider(publication_id)
        self.assertEqual(validation.status_code, 409, validation.data)
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 0)
        self.assertEqual(
            TimetablePublication.objects.get(pk=publication_id).status, "PENDING"
        )

    def test_publication_possible_une_fois_le_conflit_resolu(self):
        publication_id = self._demander()
        conflit = _draft_conflitant(self)
        self.assertEqual(self._valider(publication_id).status_code, 409)
        conflit.delete()
        validation = self._valider(publication_id)
        self.assertEqual(validation.status_code, 200, validation.data)
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 1)
        self.assertEqual(
            TimetablePublication.objects.get(pk=publication_id).status, "PUBLISHED"
        )

    def test_conflit_de_groupe_detecte(self):
        # Même promotion, même créneau, salle et enseignant différents.
        ScheduleSession.objects.create(
            module=self.module_bd,
            program=self.program,
            semester=self.semester,
            academic_year=self.year,
            level=1,
            group_label="",
            teacher=self.teacher2,
            room=self.room2,
            session_type="TD",
            date=self.monday,
            start_time=time(8, 0),
            end_time=time(9, 30),
            status="DRAFT",
            created_by=self.n1,
        )
        reponse = self.as_user(self.n1).post(
            f"{API}/publications/", {"semester": self.semester.pk}, format="json"
        )
        self.assertEqual(reponse.status_code, 409, reponse.data)
        conflits = reponse.data["error"]["details"]["conflicts"]
        types = {type_ for conflit in conflits for type_ in conflit.get("types", [])}
        self.assertIn("group", types)


class DirectPublicationTests(ScheduleTestCase):
    """I4 — CDC §3 : N1 publie et corrige son EDT, sans validation N2."""

    def setUp(self):
        super().setUp()
        self.s1 = self.create_id()  # brouillon 08:00-09:30, salle A101

    def _publier(self, user=None):
        return self.as_user(user or self.n1).post(
            f"{API}/publications/publish/", {"semester": self.semester.pk}, format="json"
        )

    def test_n1_publie_son_edt_en_une_action(self):
        reponse = self._publier()
        self.assertEqual(reponse.status_code, 201, reponse.data)
        self.assertEqual(reponse.data["status"], "PUBLISHED")
        self.assertEqual(reponse.data["published_count"], 1)
        self.assertTrue(ScheduleSession.objects.get(pk=self.s1).is_locked)
        self.assertTrue(Notification.objects.filter(title="Emploi du temps publie").exists())
        self.assertTrue(AuditEvent.objects.filter(action="schedule.publication_approved").exists())

    def test_n1_d_un_autre_departement_refuse(self):
        self.assertEqual(self._publier(self.n1_math).status_code, 403)
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 0)

    def test_enseignant_refuse(self):
        self.assertEqual(self._publier(self.teacher).status_code, 403)

    def test_n2_ne_peut_pas_publier_directement(self):
        """Doyen en lecture seule : la publication reste au departement (N1)."""
        self.assertEqual(self._publier(self.n2).status_code, 403)

    def test_conflit_bloque_la_publication_directe(self):
        _draft_conflitant(self)
        reponse = self._publier()
        self.assertEqual(reponse.status_code, 409, reponse.data)
        self.assertEqual(ScheduleSession.objects.filter(status="PUBLISHED").count(), 0)

    def test_n1_deplace_une_seance_publiee_avec_motif(self):
        self.assertEqual(self._publier().status_code, 201)
        url = f"{API}/sessions/{self.s1}/"
        sans_motif = self.as_user(self.n1).patch(
            url, {"start_time": "09:40", "end_time": "11:10"}, format="json"
        )
        self.assertEqual(sans_motif.status_code, 400, sans_motif.data)
        avec_motif = self.as_user(self.n1).patch(
            url,
            {
                "start_time": "09:40",
                "end_time": "11:10",
                "change_reason": "Deplacement demande par l'enseignant",
            },
            format="json",
        )
        self.assertEqual(avec_motif.status_code, 200, avec_motif.data)
        self.assertTrue(AuditEvent.objects.filter(action__icontains="session_corrected").exists())

    def test_n1_ne_deplace_pas_l_edt_d_un_autre_departement(self):
        self.assertEqual(self._publier().status_code, 201)
        reponse = self.as_user(self.n1_math).patch(
            f"{API}/sessions/{self.s1}/",
            {"start_time": "09:40", "end_time": "11:10", "change_reason": "Hors perimetre"},
            format="json",
        )
        self.assertIn(reponse.status_code, (403, 404))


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
        response = self.as_user(self.n3).post(f"{API}/publications/{pub}/approve/", {}, format="json")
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
            self.as_user(self.n3).post(f"{API}/publications/{pub}/approve/", {}, format="json").status_code, 409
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

        approved = self.as_user(self.n3).post(url, {}, format="json")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertEqual(TimetablePublication.objects.get(pk=pub["id"]).status, "PUBLISHED")

    def test_rejection_requires_reason(self):
        pub = self.request_pub().data["id"]
        client = self.as_user(self.n3)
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
        self.as_user(self.n3).post(f"{API}/publications/{pub}/approve/", {}, format="json")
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

    def test_n1_corrects_a_published_session_with_a_reason(self):
        """CDC §3 : N1 corrige son EDT publie, avec motif obligatoire."""
        client = self.as_user(self.n1)
        self.assertEqual(
            client.patch(
                f"{API}/sessions/{self.session_id}/", {"room": self.room2.pk}, format="json"
            ).status_code,
            400,
        )
        corrigee = client.patch(
            f"{API}/sessions/{self.session_id}/",
            {"room": self.room2.pk, "change_reason": "Salle indisponible"},
            format="json",
        )
        self.assertEqual(corrigee.status_code, 200, corrigee.data)
        self.assertEqual(ScheduleSession.objects.get(pk=self.session_id).room_id, self.room2.pk)

    def test_n3_correction_requires_reason_and_is_traced_and_notified(self):
        client = self.as_user(self.n3)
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
        response = self.as_user(self.n3).patch(
            f"{API}/sessions/{self.session_id}/",
            {"start_time": "10:30", "end_time": "11:30", "change_reason": "Decalage"},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertTrue(ScheduleSession.objects.filter(pk=other).exists())
