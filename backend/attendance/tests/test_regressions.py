"""Tests de non-regression des corrections de l'audit P3.

Chaque test cible un defaut corrige : erreurs 500 sur parametres invalides,
courses critiques (doublons concurrents), relances PROGRES infinies, fuite de
portee, telechargement d'un fichier absent, jeton QR incoherent.
"""
from __future__ import annotations

from datetime import date
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone

from academic_structure.models import (
    Department,
    Module,
    Program,
    Semester,
    TeachingUnit,
)
from attendance import qr as qr_module
from attendance.constants import (
    AttendanceStatus,
    ExclusionStatus,
    ProgresSyncStatus,
)
from attendance.exceptions import DuplicateAttendance
from attendance.models import (
    AbsenceCounter,
    AttendanceRecord,
    AttendanceSession,
    ExclusionCase,
    Justification,
    ProgresSync,
)
from attendance.services import attendance as attendance_service
from attendance.services import exclusion as exclusion_service
from attendance.services import progres as progres_service
from attendance.tests.base import API, BaseAttendanceTest

PROGRES_MOCK = {"BASE_URL": "https://progres.test", "API_KEY": "k", "PAGE_SIZE": 50}


class QueryParameterValidationTests(BaseAttendanceTest):
    """``?module_id=abc`` produisait une erreur 500 (ValueError de l'ORM)."""

    def test_non_numeric_identifiers_return_400(self):
        cases = [
            (self.teacher, "/sessions/", {"module_id": "abc"}),
            (self.n1, "/counters/", {"student_id": "x"}),
            (self.n1, "/alerts/", {"module_id": "1;drop"}),
            (self.n1, "/justifications/", {"group_id": "GL"}),
            (self.n1, "/reports/", {"module_id": "abc"}),
        ]
        for user, path, params in cases:
            with self.subTest(path=path):
                self.client.force_authenticate(user)
                response = self.client.get(f"{API}{path}", params)
                self.assertEqual(response.status_code, 400, response.data)

    def test_out_of_range_identifier_returns_400(self):
        """Au-dela de bigint, PostgreSQL leverait une DataError (500)."""
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/counters/", {"module_id": str(2**63)})
        self.assertEqual(response.status_code, 400, response.data)

    def test_invalid_date_returns_400(self):
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/reports/", {"date_from": "31/12/2025"})
        self.assertEqual(response.status_code, 400, response.data)

    def test_valid_numeric_filter_still_works(self):
        self.absences_for(self.student1, 1)
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/counters/", {"module_id": str(self.module.pk)})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)


class SessionOpeningTests(BaseAttendanceTest):
    def test_program_defaults_to_the_module_program(self):
        """Le front ne connait que le module (``my-modules``) : le parcours est deduit."""
        payload = self.session_payload()
        payload.pop("program")
        self.client.force_authenticate(self.teacher)
        response = self.client.post(f"{API}/sessions/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["program"], self.program.pk)

    def test_inactive_module_cannot_be_opened(self):
        self.module.is_active = False
        self.module.save(update_fields=["is_active"])
        response = self.open_session(expect=400)
        self.assertEqual(response.status_code, 400)

    def test_concurrent_creation_returns_the_existing_sheet(self):
        """Si la contrainte unique est violee (ouverture simultanee), pas de 500."""
        first_id = self.open_session(slot="CR-RACE")
        original_filter = AttendanceSession.objects.filter
        calls = {"count": 0}

        def racing_filter(*args, **kwargs):
            # Premier lookup : simule une ligne pas encore visible (course).
            calls["count"] += 1
            if calls["count"] == 1:
                return AttendanceSession.objects.none()
            return original_filter(*args, **kwargs)

        with patch.object(AttendanceSession.objects, "filter", side_effect=racing_filter):
            second_id = self.open_session(slot="CR-RACE", expect=201)
        self.assertEqual(first_id, second_id)
        self.assertEqual(AttendanceSession.objects.count(), 1)


class ConcurrentInsertTests(BaseAttendanceTest):
    def test_duplicate_insert_becomes_409_not_500(self):
        session_id = self.open_session()
        self.assertEqual(self.mark(session_id, "MAT001").status_code, 201)
        session = self.session_model(session_id)
        entry = session.roster_entry(matricule="MAT001")
        duplicate = attendance_service._new_record(
            session, entry, AttendanceStatus.PRESENT, "MANUAL", self.teacher
        )
        with transaction.atomic():
            with self.assertRaises(DuplicateAttendance):
                attendance_service._insert_records([duplicate])
            # La transaction englobante reste utilisable (point de sauvegarde).
            self.assertEqual(AttendanceRecord.objects.count(), 1)

    def test_mark_after_close_is_rejected(self):
        session_id = self.open_session()
        self.close_session(session_id)
        response = self.mark(session_id, "MAT001")
        self.assertEqual(response.status_code, 409, response.data)

    def test_second_close_creates_no_extra_absences(self):
        session_id = self.open_session()
        first = self.close_session(session_id)
        second = self.close_session(session_id)
        self.assertEqual(first.data["created_absent"], 3)
        self.assertTrue(second.data["already_closed"])
        self.assertEqual(AttendanceRecord.objects.count(), 3)

    def test_close_only_recalculates_students_of_the_sheet(self):
        self.absences_for(self.student2, 1)
        before = AbsenceCounter.objects.get(student=self.student2).updated_at
        self.absences_for(self.student1, 1)
        after = AbsenceCounter.objects.get(student=self.student2).updated_at
        self.assertEqual(before, after)
        self.assertEqual(AbsenceCounter.objects.get(student=self.student1).absent_count, 1)


class JustificationRaceTests(BaseAttendanceTest):
    def test_concurrent_duplicate_submission_is_a_clean_400(self):
        self.absences_for(self.student1, 1)
        record = self.records_of(self.student1)[0]
        with patch(
            "attendance.services.justifications.Justification.objects.create",
            side_effect=IntegrityError("duplicate"),
        ):
            response = self.submit_justification(record.pk)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data["error"]["code"], "validation_error")
        record.refresh_from_db()
        self.assertEqual(record.absence_state, "UNJUSTIFIED")

    def test_client_path_is_stripped_from_original_filename(self):
        self.absences_for(self.student1, 1)
        record = self.records_of(self.student1)[0]
        response = self.submit_justification(record.pk, name="C:\\Users\\me\\certificat.pdf")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Justification.objects.get().original_filename, "certificat.pdf")

    def test_missing_file_on_disk_returns_404(self):
        self.absences_for(self.student1, 1)
        record = self.records_of(self.student1)[0]
        self.assertEqual(self.submit_justification(record.pk).status_code, 201)
        justification = Justification.objects.get()
        justification.document.storage.delete(justification.document.name)
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/justifications/{justification.pk}/document/")
        self.assertEqual(response.status_code, 404)

    def test_document_is_served_as_attachment(self):
        self.absences_for(self.student1, 1)
        record = self.records_of(self.student1)[0]
        self.submit_justification(record.pk)
        justification = Justification.objects.get()
        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/justifications/{justification.pk}/document/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        # Lire le flux jusqu'au bout : le client de test ferme alors le fichier
        # sans emettre request_finished, qui fermerait la connexion de test
        # (visible sous PostgreSQL, pas avec la base SQLite en memoire).
        self.assertTrue(b"".join(response.streaming_content))


class ExclusionIntegrityTests(BaseAttendanceTest):
    def _propose(self):
        return exclusion_service.propose(
            reviewer=self.n1,
            student_id=self.student1.pk,
            module_id=self.module.pk,
            reason="Absences repetees non justifiees.",
        )

    def test_database_forbids_two_pending_proposals(self):
        self.absences_for(self.student1, 3)
        case = self._propose()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ExclusionCase.objects.create(
                student=self.student1,
                module=self.module,
                status=ExclusionStatus.PROPOSED,
                reason="doublon",
                proposed_by=self.n1,
                reference="EXC-TEST-9999",
                verification_token="t" * 32,
            )
        # Une nouvelle proposition reste possible une fois la premiere tranchee.
        case.status = ExclusionStatus.REJECTED
        case.save(update_fields=["status"])
        self.assertEqual(self._propose().status, ExclusionStatus.PROPOSED)

    def test_reference_collision_is_retried(self):
        self.absences_for(self.student1, 3)
        self.absences_for(self.student2, 3)
        existing = self._propose()
        references = iter([existing.reference, "EXC-2099-0042"])
        with patch(
            "attendance.services.exclusion._next_reference",
            side_effect=lambda: next(references),
        ):
            case = exclusion_service.propose(
                reviewer=self.n1,
                student_id=self.student2.pk,
                module_id=self.module.pk,
                reason="Absences repetees non justifiees.",
            )
        self.assertEqual(case.reference, "EXC-2099-0042")


class ProgresRegressionTests(BaseAttendanceTest):
    @override_settings(PROGRES=PROGRES_MOCK, ATTENDANCE_PROGRES_MAX_ATTEMPTS=3)
    def test_exhausted_failures_are_not_retried_forever(self):
        self.absences_for(self.student1, 1)
        ProgresSync.objects.update(status=ProgresSyncStatus.FAILED, attempts=3)
        with patch(
            "attendance.services.progres.AttendanceProgresClient.push_absence"
        ) as sender:
            result = progres_service.sync_pending()
        sender.assert_not_called()
        self.assertEqual(result["failed"] + result["sent"], 0)

    @override_settings(PROGRES=PROGRES_MOCK)
    def test_scheduled_retry_is_not_sent_early(self):
        self.absences_for(self.student1, 1)
        ProgresSync.objects.update(
            status=ProgresSyncStatus.FAILED,
            attempts=1,
            next_attempt_at=timezone.now() + timezone.timedelta(minutes=5),
        )
        with patch(
            "attendance.services.progres.AttendanceProgresClient.push_absence"
        ) as sender:
            progres_service.sync_pending()
        sender.assert_not_called()

    def test_status_is_scoped_to_the_reviewer_programs(self):
        self.absences_for(self.student1, 1)
        # Une absence d'un autre departement, hors portee du N1 INFO.
        other_department = Department.objects.create(
            faculty=self.faculty, code="MATH", name="Mathematiques"
        )
        other_program = Program.objects.create(
            department=other_department, code="MA", name="Maths"
        )
        semester = Semester.objects.create(
            program=other_program, academic_year=self.year, number=1
        )
        unit = TeachingUnit.objects.create(
            program=other_program, semester=semester, code="UE1", name="UE"
        )
        module = Module.objects.create(teaching_unit=unit, code="AN", name="Analyse")
        session = AttendanceSession.objects.create(
            module=module,
            program=other_program,
            academic_year=self.year,
            teacher=self.other_teacher,
            session_date=date.today(),
        )
        record = AttendanceRecord.objects.create(
            attendance_session=session,
            student=self.outsider,
            matricule="MAT900",
            status=AttendanceStatus.ABSENT,
            method="MANUAL",
        )
        ProgresSync.objects.create(record=record, idempotency_key="other-1")

        self.client.force_authenticate(self.n1)
        response = self.client.get(f"{API}/progres/status/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["items"]), 1)
        self.assertEqual(sum(response.data["counts"].values()), 1)
        self.assertNotIn("other-1", [i["idempotency_key"] for i in response.data["items"]])


class QrTokenConsistencyTests(BaseAttendanceTest):
    def test_token_label_and_signature_use_the_same_slot(self):
        """Deux appels a ``current_slot`` a cheval sur une rotation desynchronisaient le jeton."""
        session = self.session_model(self.open_session())
        session.qr_secret = qr_module.new_secret()
        with patch.object(qr_module, "current_slot", side_effect=[100, 101]):
            token = qr_module.make_token(session)
        session_part, slot, signature = token.split(".")
        self.assertEqual(slot, "100")
        self.assertEqual(signature, qr_module._signature(session.qr_secret, session.pk, 100))


class CounterLockTests(BaseAttendanceTest):
    """Le recalcul verrouille la ligne compteur avant de lire les enregistrements.

    La course elle-meme (deux clotures simultanees du meme module) n'est
    reproductible qu'avec PostgreSQL ; ces tests couvrent le chemin de
    creation/verrouillage et le resultat du recalcul.
    """

    def test_recalculate_creates_and_fills_missing_counter(self):
        from attendance.services import counters as counter_service

        self.absences_for(self.student1, 2)
        AbsenceCounter.objects.filter(student=self.student1).delete()
        counter = counter_service.recalculate(self.student1.pk, self.module.pk)
        self.assertEqual(
            (counter.total_sessions, counter.unjustified_count, counter.program_id),
            (2, 2, self.program.pk),
        )
        self.assertEqual(AbsenceCounter.objects.filter(student=self.student1).count(), 1)

    def test_recalculate_without_records_keeps_a_single_zero_counter(self):
        from attendance.services import counters as counter_service

        counter = counter_service.recalculate(self.student1.pk, self.module.pk)
        again = counter_service.recalculate(self.student1.pk, self.module.pk)
        self.assertEqual(counter.pk, again.pk)
        self.assertEqual((again.total_sessions, again.unjustified_count), (0, 0))
