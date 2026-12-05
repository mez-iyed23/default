"""CDC M1 : examens (EMD) — saisie, conflits, publication et visibilite."""
from __future__ import annotations

from datetime import timedelta

from schedule.models import ExamSession, Room, ScheduleSession

from .base import API, ScheduleTestCase

EXAMS = f"{API}/exams"


class ExamTests(ScheduleTestCase):
    def payload_exam(self, **overrides) -> dict:
        data = {
            "module": self.module.pk,
            "room": self.amphi.pk,
            "date": self.monday.isoformat(),
            "start_time": "08:00",
            "end_time": "10:00",
            "notes": "EMD S1",
        }
        data.update(overrides)
        return data

    def create_exam(self, user=None, expect=201, **overrides):
        response = self.as_user(user or self.n1).post(EXAMS + "/", self.payload_exam(**overrides), format="json")
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def test_create_and_list_exam(self):
        response = self.create_exam()
        self.assertEqual(response.data["status"], "DRAFT")
        self.assertEqual(response.data["module_code"], self.module.full_code)
        self.assertEqual(response.data["group"], "GL - niveau 1")
        self.assertEqual(ExamSession.objects.count(), 1)

        listing = self.as_user(self.n1).get(EXAMS + "/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 1)

    def test_room_and_section_conflicts_are_blocking(self):
        self.create_exam()
        same_room = self.create_exam(expect=409)
        self.assertEqual(same_room.data["error"]["code"], "conflict")
        kinds = same_room.data["error"]["details"]["conflicts"][0]["types"]
        self.assertIn("room", kinds)
        self.assertIn("group", kinds)

        # Meme section (parcours + niveau), autre salle : conflit de groupe.
        other_room = self.create_exam(expect=409, room=self.room.pk)
        self.assertEqual(other_room.data["error"]["details"]["conflicts"][0]["types"], ["group"])

        # Autre module du meme niveau : toujours la meme section.
        self.create_exam(expect=409, module=self.module_bd.pk, room=self.room2.pk)

    def test_different_section_or_day_is_free(self):
        self.create_exam()
        self.create_exam(module=self.module_l2.pk, room=self.room2.pk)  # niveau 2
        self.create_exam(date=(self.monday + timedelta(days=1)).isoformat())
        self.assertEqual(ExamSession.objects.count(), 3)

    def test_session_creation_detects_exam(self):
        self.create_exam(start_time="08:00", end_time="09:30")
        response = self.create(expect=409, start_time="09:00", end_time="10:30")
        conflicts = response.data["error"]["details"]["conflicts"]
        self.assertTrue(any(item.get("source") == "exam" for item in conflicts))

    def test_exam_creation_detects_existing_session(self):
        self.create(start_time="08:00", end_time="09:30")
        response = self.create_exam(expect=409, start_time="09:00", end_time="10:30")
        self.assertTrue(response.data["error"]["details"]["conflicts"])

    def test_conflict_check_endpoint_saves_nothing(self):
        self.create_exam()
        response = self.as_user(self.n1).post(
            EXAMS + "/conflicts/",
            {
                "module": self.module_bd.pk,
                "room": self.amphi.pk,
                "date": self.monday.isoformat(),
                "start_time": "09:00",
                "end_time": "11:00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["has_conflicts"])
        self.assertEqual(ExamSession.objects.count(), 1)

    def test_capacity_is_enforced(self):
        small = Room.objects.create(code="MINI", name="Mini", capacity=1, kind="AMPHI", faculty=self.faculty)
        response = self.create_exam(expect=400, room=small.pk)
        self.assertEqual(response.data["error"]["code"], "validation_error")
        self.assertIn("Capacite", str(response.data["error"]["message"]))

    def test_teacher_cannot_manage_exams(self):
        self.as_user(self.teacher).post(EXAMS + "/", self.payload_exam(), format="json")
        self.assertEqual(ExamSession.objects.count(), 0)
        listing = self.as_user(self.teacher).get(EXAMS + "/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 0)

    def test_out_of_scope_admin_cannot_create(self):
        response = self.as_user(self.n1_math).post(EXAMS + "/", self.payload_exam(), format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(ExamSession.objects.count(), 0)

    def test_draft_is_hidden_from_students_until_published(self):
        exam_id = self.create_exam().data["id"]
        self.assertEqual(self.as_user(self.student1).get(EXAMS + "/").data["count"], 0)
        self.assertEqual(self.as_user(self.teacher).get(EXAMS + "/").data["count"], 1)
        self.assertEqual(self.as_user(self.outsider).get(EXAMS + "/").data["count"], 0)

        published = self.as_user(self.n1).post(f"{EXAMS}/{exam_id}/publish/", {}, format="json")
        self.assertEqual(published.status_code, 200, published.data)
        self.assertEqual(published.data["status"], "PUBLISHED")
        self.assertEqual(self.as_user(self.student1).get(EXAMS + "/").data["count"], 1)

    def test_published_exam_is_locked(self):
        exam_id = self.create_exam().data["id"]
        self.as_user(self.n1).post(f"{EXAMS}/{exam_id}/publish/", {}, format="json")
        patched = self.as_user(self.n1).patch(
            f"{EXAMS}/{exam_id}/", {"notes": "modifie"}, format="json"
        )
        self.assertEqual(patched.status_code, 409)
        deleted = self.as_user(self.n1).delete(f"{EXAMS}/{exam_id}/")
        self.assertEqual(deleted.status_code, 409)
        self.assertTrue(ExamSession.objects.filter(pk=exam_id).exists())

    def test_emd_pdf_per_specialty(self):
        self.create_exam()
        response = self.as_user(self.n1).get(
            f"{API}/reports/emd.pdf?program={self.program.pk}&date_from={self.monday}"
            f"&date_to={(self.monday + timedelta(days=7))}"
        )
        self.assertEqual(response.status_code, 200, response.content[:200])
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

        self.assertEqual(
            self.as_user(self.student1).get(f"{API}/reports/emd.pdf?program={self.program.pk}").status_code,
            403,
        )

    def test_exam_does_not_disturb_publication_tests(self):
        # Les EMD ne sont pas des seances P3 : elles ne creent aucune feuille.
        self.create_exam()
        self.assertEqual(ScheduleSession.objects.count(), 0)
