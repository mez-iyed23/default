"""CDC RG-21 / E-10 : choix de l'etudiant endette en cas de chevauchement."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, time
from unittest.mock import patch

from academic_structure.models import DebtEnrollment
from django.utils import timezone
from schedule.constants import SessionStatus, SessionType
from schedule.debt_choices import services as debt_choice_services
from schedule.models import DebtSessionChoice, ScheduleSession

from .base import API, ScheduleTestCase


@contextmanager
def frozen(moment):
    """Fige ``timezone.now`` (meme convention que attendance/tests/test_time_window.py)."""
    with patch("django.utils.timezone.now", return_value=moment):
        yield


class DebtChoiceServiceTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        # self.outsider est inscrit P1 dans other_program/niveau 1 (base.py) et
        # prend en dette le module ALGO (self.module) de self.program.
        self.debt = DebtEnrollment.objects.create(
            student=self.outsider,
            module=self.module,
            academic_year=self.year,
            original_program=self.other_program,
            original_level=1,
        )
        self.home_session = ScheduleSession.objects.create(
            module=self.other_module,
            program=self.other_program,
            semester=self.semester,
            academic_year=self.year,
            level=1,
            teacher=self.teacher2,
            room=self.room,
            date=self.monday,
            start_time="08:00",
            end_time="09:30",
            session_type=SessionType.CM,
            status=SessionStatus.PUBLISHED,
        )
        self.debt_session = ScheduleSession.objects.create(
            module=self.module,
            program=self.program,
            semester=self.semester,
            academic_year=self.year,
            level=1,
            teacher=self.teacher,
            room=self.room2,
            date=self.monday,
            start_time="08:00",
            end_time="09:30",
            session_type=SessionType.CM,
            status=SessionStatus.PUBLISHED,
        )

    def test_conflicts_detects_the_overlap(self):
        pairs = debt_choice_services.conflicts(self.debt)
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0]["debt_session"].pk, self.debt_session.pk)
        self.assertEqual(pairs[0]["home_session"].pk, self.home_session.pk)

    def test_no_conflict_when_schedules_do_not_overlap(self):
        self.home_session.start_time = "10:00"
        self.home_session.end_time = "11:30"
        self.home_session.save()
        self.assertEqual(debt_choice_services.conflicts(self.debt), [])

    def test_eligible_sessions_lists_both_sides(self):
        sessions = debt_choice_services.eligible_sessions(self.debt)
        self.assertEqual({s.pk for s in sessions}, {self.debt_session.pk, self.home_session.pk})

    def test_student_can_choose_the_debt_session(self):
        debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=self.debt_session.pk)
        choice = DebtSessionChoice.objects.get(debt_enrollment=self.debt)
        self.assertEqual(choice.chosen_session_id, self.debt_session.pk)
        self.assertEqual(choice.created_by, self.outsider)

    def test_n1_of_the_department_can_choose_on_the_students_behalf(self):
        debt_choice_services.choose(actor=self.n1, debt=self.debt, session_id=self.home_session.pk)
        choice = DebtSessionChoice.objects.get(debt_enrollment=self.debt)
        self.assertEqual(choice.chosen_session_id, self.home_session.pk)

    def test_unrelated_student_cannot_choose(self):
        from core.exceptions import PermissionDeniedError

        with self.assertRaises(PermissionDeniedError):
            debt_choice_services.choose(actor=self.student1, debt=self.debt, session_id=self.debt_session.pk)

    def test_cannot_choose_an_arbitrary_session(self):
        from rest_framework.exceptions import ValidationError

        other = ScheduleSession.objects.create(
            module=self.module_bd,
            program=self.program,
            semester=self.semester,
            academic_year=self.year,
            level=1,
            teacher=self.teacher,
            room=self.room,
            date=self.monday,
            start_time="14:00",
            end_time="15:30",
            session_type=SessionType.CM,
            status=SessionStatus.PUBLISHED,
        )
        with self.assertRaises(ValidationError):
            debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=other.pk)

    def test_choosing_again_replaces_the_previous_choice(self):
        debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=self.debt_session.pk)
        debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=self.home_session.pk)
        self.assertEqual(DebtSessionChoice.objects.filter(debt_enrollment=self.debt).count(), 1)
        choice = DebtSessionChoice.objects.get(debt_enrollment=self.debt)
        self.assertEqual(choice.chosen_session_id, self.home_session.pk)

    def test_weekly_recurring_choice_applies_to_every_dated_instance(self):
        """E-10 : un seul choix couvre toute la serie hebdomadaire, pas seance par seance."""
        next_week_home = ScheduleSession.objects.create(
            module=self.other_module, program=self.other_program, semester=self.semester,
            academic_year=self.year, level=1, teacher=self.teacher2, room=self.room,
            date=self.monday.replace(day=self.monday.day), session_type=SessionType.CM,
            status=SessionStatus.PUBLISHED, start_time="08:00", end_time="09:30",
        )
        # Meme jour de semaine / horaires que self.home_session, une semaine plus tard.
        from datetime import timedelta

        next_week_home.date = self.monday + timedelta(days=7)
        next_week_home.save()
        next_week_home.refresh_from_db()
        debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=self.debt_session.pk)
        self.assertFalse(debt_choice_services.is_attending(self.debt, next_week_home) is True)
        self.assertIn(self.outsider.pk, debt_choice_services.students_skipping(next_week_home))

    def test_is_attending_defaults_to_true_without_a_choice(self):
        self.assertTrue(debt_choice_services.is_attending(self.debt, self.debt_session))

    def test_group_label_scopes_the_debt_to_a_subgroup(self):
        self.debt.group_label = "G1"
        self.debt.save()
        self.debt_session.group_label = "G2"
        self.debt_session.save()
        self.assertEqual(debt_choice_services.conflicts(self.debt), [])

    def test_two_distinct_weekly_conflicts_are_chosen_independently(self):
        """Reproduit le cas reel du kit de demo (I8) : une meme dette peut avoir
        DEUX chevauchements hebdomadaires distincts (ex. grille normale et
        grille Ramadan, qui ne partagent ni jour ni horaires) — chacun doit se
        choisir independamment de l'autre, sans qu'un choix n'affecte le
        second creneau, ni qu'il s'affiche comme « choisi » sans l'etre."""
        from datetime import timedelta

        tuesday = self.monday + timedelta(days=1)
        second_home = ScheduleSession.objects.create(
            module=self.other_module, program=self.other_program, semester=self.semester,
            academic_year=self.year, level=1, teacher=self.teacher2, room=self.room,
            date=tuesday, start_time="10:00", end_time="11:30",
            session_type=SessionType.CM, status=SessionStatus.PUBLISHED,
        )
        second_debt = ScheduleSession.objects.create(
            module=self.module, program=self.program, semester=self.semester,
            academic_year=self.year, level=1, teacher=self.teacher, room=self.room2,
            date=tuesday, start_time="10:00", end_time="11:30",
            session_type=SessionType.CM, status=SessionStatus.PUBLISHED,
        )
        # start_time/end_time restent des chaines tant que l'objet n'est pas
        # relu : same_slot() compare des valeurs typees (meme convention que
        # test_weekly_recurring_choice_applies_to_every_dated_instance).
        second_home.refresh_from_db()
        second_debt.refresh_from_db()
        self.home_session.refresh_from_db()
        self.debt_session.refresh_from_db()

        pairs = debt_choice_services.conflicts(self.debt)
        self.assertEqual(len(pairs), 2)

        # Choisir la dette sur le premier creneau (lundi) ne doit rien dire du second (mardi).
        debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=self.debt_session.pk)
        payload = debt_choice_services.payload(self.debt)
        by_weekday = {c["weekday"]: c for c in payload["conflicts"]}
        self.assertEqual(by_weekday[self.monday.weekday()]["chosen_session"], self.debt_session.pk)
        self.assertIsNone(by_weekday[tuesday.weekday()]["chosen_session"])

        # Choisir la cohorte d'origine sur le second creneau (mardi) ne doit pas
        # ecraser le choix deja fait sur le premier (lundi).
        debt_choice_services.choose(actor=self.outsider, debt=self.debt, session_id=second_home.pk)
        payload = debt_choice_services.payload(self.debt)
        by_weekday = {c["weekday"]: c for c in payload["conflicts"]}
        self.assertEqual(by_weekday[self.monday.weekday()]["chosen_session"], self.debt_session.pk)
        self.assertEqual(by_weekday[tuesday.weekday()]["chosen_session"], second_home.pk)

        self.assertEqual(DebtSessionChoice.objects.filter(debt_enrollment=self.debt).count(), 2)
        # Lundi : choix = la dette -> suivie, cohorte d'origine sautee ce jour-la.
        self.assertTrue(debt_choice_services.is_attending(self.debt, self.debt_session))
        self.assertTrue(debt_choice_services.is_skipping_home(self.debt, self.home_session))
        # Mardi : choix = la cohorte d'origine -> dette non suivie, cohorte non sautee.
        self.assertFalse(debt_choice_services.is_attending(self.debt, second_debt))
        self.assertFalse(debt_choice_services.is_skipping_home(self.debt, second_home))


class DebtSessionChoiceApiTests(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.debt = DebtEnrollment.objects.create(
            student=self.outsider, module=self.module, academic_year=self.year,
            original_program=self.other_program, original_level=1,
        )
        self.home_session = ScheduleSession.objects.create(
            module=self.other_module, program=self.other_program, semester=self.semester,
            academic_year=self.year, level=1, teacher=self.teacher2, room=self.room,
            date=self.monday, start_time="08:00", end_time="09:30",
            session_type=SessionType.CM, status=SessionStatus.PUBLISHED,
        )
        self.debt_session = ScheduleSession.objects.create(
            module=self.module, program=self.program, semester=self.semester,
            academic_year=self.year, level=1, teacher=self.teacher, room=self.room2,
            date=self.monday, start_time="08:00", end_time="09:30",
            session_type=SessionType.CM, status=SessionStatus.PUBLISHED,
        )

    def test_student_reads_their_own_conflicts(self):
        response = self.as_user(self.outsider).get(f"{API}/debt-choices/{self.debt.pk}/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["has_conflicts"])
        self.assertEqual(len(response.data["conflicts"]), 1)

    def test_student_posts_their_choice(self):
        response = self.as_user(self.outsider).post(
            f"{API}/debt-choices/{self.debt.pk}/", {"session": self.debt_session.pk}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["conflicts"][0]["chosen_session"], self.debt_session.pk)

    def test_other_student_forbidden(self):
        response = self.as_user(self.student1).get(f"{API}/debt-choices/{self.debt.pk}/")
        self.assertEqual(response.status_code, 403)

    def test_my_debt_choices_lists_own_debts_only(self):
        response = self.as_user(self.outsider).get(f"{API}/debt-choices/mine/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["debt_enrollment"], self.debt.pk)

        empty = self.as_user(self.student1).get(f"{API}/debt-choices/mine/")
        self.assertEqual(empty.data, [])


class DebtChoiceAttendanceIntegrationTests(ScheduleTestCase):
    """RG-21 / E-10 bout-en-bout : le choix pilote le roster de presence M1/M2,
    pas seulement l'API de choix. Reproduit la structure du kit de demo (I8) :
    dette et cohorte d'origine dans le MEME parcours/niveau, distinguees par
    sous-groupe (``original_group_label`` vs ``group_label`` de la seance)."""

    def setUp(self):
        super().setUp()
        self.outsider.first_name, self.outsider.last_name = "Ines", "Ferhat"
        self.outsider.save()
        self.enroll(self.outsider, level=1, program=self.program)  # G2, dans self.program cette fois
        self.debt = DebtEnrollment.objects.create(
            student=self.outsider,
            module=self.module_bd,  # module en dette (rattrapage)
            academic_year=self.year,
            original_program=self.program,
            original_level=1,
            original_group_label="G2",
            group_label="RATT",
        )
        self.home_session = ScheduleSession.objects.create(
            module=self.module,  # module normalement suivi par sa cohorte G2
            program=self.program, semester=self.semester, academic_year=self.year,
            level=1, group_label="G2", teacher=self.teacher, room=self.room,
            date=self.monday, start_time="08:00", end_time="09:30",
            session_type=SessionType.CM, status=SessionStatus.PUBLISHED,
        )
        self.debt_session = ScheduleSession.objects.create(
            module=self.module_bd,  # seance de rattrapage (RATT), meme creneau
            program=self.program, semester=self.semester, academic_year=self.year,
            level=1, group_label="RATT", teacher=self.teacher, room=self.room2,
            date=self.monday, start_time="08:00", end_time="09:30",
            session_type=SessionType.TD, status=SessionStatus.PUBLISHED,
        )
        # self.student2 est deja inscrit P1 dans self.program/niveau 1 (base.py) :
        # un etudiant non endette, pour verifier qu'il n'est jamais affecte.

    def _open(self, module, program, level, teacher, linked):
        from attendance.services.attendance import open_session

        moment = timezone.make_aware(
            datetime.combine(self.monday, time(8, 5)), timezone.get_current_timezone()
        )
        with frozen(moment):
            return open_session(
                teacher=teacher, module=module, program=program, level=level,
                academic_year=self.year, session_date=self.monday,
                timetable_session_id=linked.pk, session_type=linked.session_type,
            )

    def test_before_any_choice_student_appears_in_both_rosters(self):
        """Avant un choix, l'ambiguite n'est pas tranchee : l'etudiant figure
        dans les deux feuilles (comportement par defaut sur, pas d'oubli)."""
        home_sheet = self._open(self.module, self.program, 1, self.teacher, self.home_session)
        debt_sheet = self._open(self.module_bd, self.program, 1, self.teacher, self.debt_session)
        self.assertIn(self.outsider.pk, {e["id"] for e in home_sheet.roster})
        self.assertIn(self.outsider.pk, {e["id"] for e in debt_sheet.roster})

    def test_choosing_the_debt_session_excludes_student_from_home_roster(self):
        from schedule.debt_choices.services import choose

        choose(actor=self.outsider, debt=self.debt, session_id=self.debt_session.pk)
        home_sheet = self._open(self.module, self.program, 1, self.teacher, self.home_session)
        debt_sheet = self._open(self.module_bd, self.program, 1, self.teacher, self.debt_session)
        self.assertNotIn(self.outsider.pk, {e["id"] for e in home_sheet.roster})
        self.assertIn(self.outsider.pk, {e["id"] for e in debt_sheet.roster})
        # Le reste de la cohorte G2 n'est jamais affecte par le choix d'un seul etudiant.
        self.assertIn(self.student2.pk, {e["id"] for e in home_sheet.roster})

    def test_choosing_the_home_session_excludes_student_from_debt_roster(self):
        from schedule.debt_choices.services import choose

        choose(actor=self.outsider, debt=self.debt, session_id=self.home_session.pk)
        home_sheet = self._open(self.module, self.program, 1, self.teacher, self.home_session)
        debt_sheet = self._open(self.module_bd, self.program, 1, self.teacher, self.debt_session)
        self.assertIn(self.outsider.pk, {e["id"] for e in home_sheet.roster})
        self.assertNotIn(self.outsider.pk, {e["id"] for e in debt_sheet.roster})

    def test_absences_and_counters_follow_the_chosen_session_only(self):
        """Marque present sur la seance choisie, absent (via cloture) sur
        l'autre : seul le module choisi recoit l'absence/compte RG-21."""
        from attendance.services.attendance import mark
        from attendance.services.counters import recalculate
        from schedule.debt_choices.services import choose

        choose(actor=self.outsider, debt=self.debt, session_id=self.debt_session.pk)
        debt_sheet = self._open(self.module_bd, self.program, 1, self.teacher, self.debt_session)
        mark(debt_sheet, self.teacher, student_id=self.outsider.pk, status="PRESENT")

        # Exclu du roster d'origine : impossible de le marquer sur cette feuille.
        home_sheet = self._open(self.module, self.program, 1, self.teacher, self.home_session)
        from attendance.exceptions import NotInGroup

        with self.assertRaises(NotInGroup):
            mark(home_sheet, self.teacher, student_id=self.outsider.pk, status="ABSENT")

        debt_counter = recalculate(self.outsider.pk, self.module_bd.pk)
        self.assertEqual(debt_counter.counted_unjustified_count, 0)  # present, pas d'absence
        from attendance.models import AbsenceCounter

        self.assertFalse(
            AbsenceCounter.objects.filter(student=self.outsider, module=self.module).exists()
        )

    def test_api_conflicts_report_the_correct_original_group(self):
        """La seance d'origine signalee porte bien le groupe reel de
        l'etudiant (G2), pas un groupe par defaut (G1) — bug corrige en I3v2."""
        response = self.as_user(self.outsider).get(f"{API}/debt-choices/{self.debt.pk}/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["conflicts"]), 1)
        self.assertEqual(response.data["conflicts"][0]["home_session"], self.home_session.pk)
