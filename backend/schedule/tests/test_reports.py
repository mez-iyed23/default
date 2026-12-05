"""CDC M5 / M6 : rapports reels (occupation des salles, charge enseignante,
comparaison des departements) et editions PDF, dans le perimetre du role.
"""
from __future__ import annotations

from datetime import time, timedelta

from schedule.constants import PublicationStatus
from schedule.models import ExamSession, Room, TeacherWorkloadProfile, TimetablePublication
from schedule.reports.services import COLONNE_CRENEAU, CELLULE, exam_document, timetable_lines

from .base import API, ScheduleTestCase


class PdfContentTests(ScheduleTestCase):
    """I6 / D-01 et D-02 : les PDF officiels ne contiennent que du publie."""

    def setUp(self):
        super().setUp()
        self.create()  # lundi 08:00-09:30 CM
        self.create(
            module=self.module_bd.pk,
            teacher=self.teacher2.pk,
            room=self.room2.pk,
            start_time="09:40",
            end_time="11:10",
        )
        self.sunday = self.monday - timedelta(days=1)
        self.thursday = self.monday + timedelta(days=3)

    def _lignes(self, **params):
        return timetable_lines(
            user=self.n1, date_from=self.sunday, date_to=self.thursday, **params
        )[1]

    def test_d01_exclut_les_brouillons(self):
        self.publish_all()  # ALGO CM 08:00 et BD CM 09:40 publiees
        # Brouillon sur un creneau officiel, reconnaissable a son type (TD).
        self.create(
            module=self.module_bd.pk,
            teacher=self.teacher2.pk,
            room=self.amphi.pk,
            session_type="TD",
            start_time="14:40",
            end_time="16:10",
        )
        texte = "\n".join(self._lignes(program_id=self.program.pk))
        self.assertIn("ALGO CM", texte)
        self.assertIn("BD CM", texte)
        self.assertNotIn("BD TD", texte)
        self.assertNotIn("AMPHI1", texte)
        self.assertIn("2 seance(s) publiee(s)", texte)

    def test_d01_grille_par_section_et_groupe(self):
        self.publish_all()
        self.create(group_label="G1", start_time="14:40", end_time="16:10")
        self.publish_all()
        lignes = self._lignes(program_id=self.program.pk)
        texte = "\n".join(lignes)
        self.assertIn("Dimanche", texte)
        self.assertIn("08:00-09:30", texte)
        self.assertIn("GL N1 - promotion entiere", lignes)
        self.assertIn("GL N1 - groupe G1", lignes)
        self.assertNotIn("Seances hors grille", texte)
        # La grille du groupe G1 ne contient que sa propre seance.
        grille_g1 = "\n".join(lignes[lignes.index("GL N1 - groupe G1"):])
        self.assertIn("ALGO CM", grille_g1)
        self.assertNotIn("BD CM", grille_g1)

    def test_d01_seance_hors_grille_listee(self):
        """Une seance hors creneau officiel n'est pas perdue : elle est listee a part."""
        self.create(start_time="14:00", end_time="15:30")
        self.publish_all()
        texte = "\n".join(self._lignes(program_id=self.program.pk))
        self.assertIn("Seances hors grille :", texte)
        self.assertIn("14:00-15:30  Algorithmique (CM)  salle A101", texte)

    def test_d01_metadonnees_de_publication(self):
        self.publish_all()
        texte = "\n".join(self._lignes(program_id=self.program.pk))
        self.assertIn("Semestre :", texte)
        self.assertIn("Publication n°", texte)
        self.assertIn("Edite le", texte)

    def test_d01_filtre_par_semestre(self):
        self.publish_all()
        texte = "\n".join(self._lignes(semester_id=self.semester3.pk))
        self.assertIn("Aucune seance publiee", texte)

    def test_d01_a3_support_lit_sans_perimetre(self):
        """CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule
        (◎) a D-01, sans perimetre restreint (role attribue sans portee,
        comme pour l'EDT : voir test_timetable.py). Regression : ``_scope``
        ignorait ce role et renvoyait un ensemble vide au lieu de None, ce
        qui videait silencieusement l'edition (200 avec 0 seance)."""
        self.publish_all()
        texte = "\n".join(
            timetable_lines(user=self.support, date_from=self.sunday, date_to=self.thursday)[1]
        )
        self.assertIn("ALGO CM", texte)
        self.assertIn("2 seance(s) publiee(s)", texte)

    def test_d02_exclut_les_emd_non_publiees(self):
        ExamSession.objects.create(
            academic_year=self.year,
            module=self.module,
            program=self.program,
            level=1,
            date=self.monday,
            start_time=time(8, 0),
            end_time=time(10, 0),
            room=self.amphi,
            status="PUBLISHED",
        )
        ExamSession.objects.create(
            academic_year=self.year,
            module=self.module_bd,
            program=self.program,
            level=1,
            date=self.monday,
            start_time=time(10, 0),
            end_time=time(12, 0),
            room=self.amphi,
            status="DRAFT",
        )
        texte = "\n".join(exam_document(user=self.n1)[1])
        self.assertIn("ALGO - Algorithmique", texte)
        self.assertNotIn("BD", texte)
        self.assertNotIn("Bases de donnees", texte)
        self.assertIn("1 examen(s) publie(s)", texte)

    def _emd(self, **overrides):
        data = dict(
            academic_year=self.year, module=self.module, program=self.program, level=1,
            date=self.monday, start_time=time(8, 0), end_time=time(10, 0), room=self.amphi,
            status="PUBLISHED",
        )
        data.update(overrides)
        return ExamSession.objects.create(**data)

    def test_d02_colonnes_du_cdc(self):
        """D-02 : matiere, date (jour en francais), creneau, salle, section."""
        self._emd()
        texte = "\n".join(exam_document(user=self.n1, program_id=self.program.pk)[1])
        self.assertIn(f"Lundi {self.monday:%d/%m/%Y}", texte)
        self.assertIn("08:00-10:00  ALGO - Algorithmique  salle AMPHI1  section GL N1", texte)
        self.assertIn("Departement : INFO Informatique", texte)
        self.assertIn("Edite le", texte)
        self.assertIn("Surveillants", texte)

    def test_d02_pdf_http_accepte_application_pdf(self):
        """Le client web telecharge avec ``Accept: application/pdf`` (pas de 406)."""
        self._emd()
        self._emd(module=self.module_bd, start_time=time(10, 0), end_time=time(12, 0), status="DRAFT")
        response = self.as_user(self.n1).get(
            f"{API}/reports/emd.pdf", {"program": self.program.pk}, HTTP_ACCEPT="application/pdf"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn(b"ALGO - Algorithmique", response.content)
        self.assertNotIn(b"Bases de donnees", response.content)

    def test_d02_perimetre(self):
        self._emd()
        response = self.as_user(self.n1_math).get(
            f"{API}/reports/emd.pdf", {"program": self.program.pk}, HTTP_ACCEPT="application/pdf"
        )
        self.assertEqual(response.status_code, 403)
        texte = "\n".join(exam_document(user=self.n1_math)[1])
        self.assertIn("Aucun examen publie", texte)
        self.assertNotIn("Algorithmique", texte)
        self.assertEqual(
            self.as_user(self.student1).get(f"{API}/reports/emd.pdf", HTTP_ACCEPT="application/pdf").status_code,
            403,
        )

    def test_d02_a3_support_lit_les_emd(self):
        """CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule
        (◎) a D-02, comme a D-01 (voir test_d01_a3_support_lit_sans_perimetre)."""
        self._emd()
        texte = "\n".join(exam_document(user=self.support)[1])
        self.assertIn("ALGO - Algorithmique", texte)
        response = self.as_user(self.support).get(
            f"{API}/reports/emd.pdf", {"program": self.program.pk}, HTTP_ACCEPT="application/pdf"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ALGO - Algorithmique", response.content)

    def test_d01_grille_alignee_par_jour(self):
        """La cellule du lundi 08:00 est bien dans la colonne « Lundi »."""
        self.publish_all()
        lignes = self._lignes(program_id=self.program.pk)
        entete = next(ligne for ligne in lignes if ligne.startswith("Creneau"))
        self.assertEqual(entete.index("Lundi"), COLONNE_CRENEAU + CELLULE)
        ligne_8h = next(ligne for ligne in lignes if ligne.startswith("08:00-09:30"))
        self.assertEqual(ligne_8h.index("ALGO CM"), COLONNE_CRENEAU + CELLULE)
        ligne_9h40 = next(ligne for ligne in lignes if ligne.startswith("09:40-11:10"))
        self.assertEqual(ligne_9h40.index("BD CM"), COLONNE_CRENEAU + CELLULE)
        self.assertIn("Matieres : ALGO = Algorithmique ; BD = Bases de donnees", "\n".join(lignes))

    def test_d01_publication_la_plus_recente(self):
        self.publish_all()
        self.create(start_time="14:40", end_time="16:10")
        self.publish_all()
        derniere = (
            TimetablePublication.objects.filter(semester=self.semester, status=PublicationStatus.PUBLISHED)
            .order_by("-decided_at", "-pk").first()
        )
        texte = "\n".join(self._lignes(program_id=self.program.pk))
        self.assertIn(f"Publication n°{derniere.pk} du", texte)
        self.assertIn("Semestre : S1 - annee 2025-2026", texte)
        self.assertIn("Specialite : GL - Genie Logiciel", texte)
        self.assertIn("Departement : INFO Informatique", texte)

    def test_d01_date_de_publication_sans_demande(self):
        """Seances publiees sans ``TimetablePublication`` (jeu de donnees) :
        la date portee par les seances est editee, pas « aucune publication »."""
        from django.utils import timezone

        from schedule.models import ScheduleSession

        moment = timezone.now().replace(microsecond=0)
        ScheduleSession.objects.filter(program=self.program).update(status="PUBLISHED", published_at=moment)
        texte = "\n".join(self._lignes(program_id=self.program.pk))
        self.assertIn(f"publie le {timezone.localtime(moment):%d/%m/%Y %H:%M}", texte)
        self.assertNotIn("Publication n°", texte)

    def test_d01_semestre_retient_ses_seances(self):
        self.publish_all()
        texte = "\n".join(self._lignes(semester_id=self.semester.pk))
        self.assertIn("ALGO CM", texte)
        self.assertIn("2 seance(s) publiee(s)", texte)

    def test_d03_grille_enseignant(self):
        """D-03 : grille de la semaine avec matiere, type, groupe, salle."""
        self.create(group_label="G1", start_time="13:00", end_time="14:30")
        self.publish_all()
        texte = "\n".join(self._lignes(teacher_id=self.teacher.pk))
        self.assertIn("Enseignant : Karim Bensalem", texte)
        self.assertIn("Grille de la semaine", texte)
        self.assertIn("ALGO CM", texte)
        self.assertIn("GL N1 G1", texte)
        self.assertIn("A101", texte)
        self.assertNotIn("BD CM", texte)  # seance de l'autre enseignant

    def test_d01_pdf_reel_police_a_chasse_fixe(self):
        """Le PDF genere contient la grille en Courier, espaces conserves."""
        self.publish_all()
        response = self.as_user(self.n1).get(
            f"{API}/reports/timetable.pdf",
            {"date_from": self.sunday.isoformat(), "date_to": self.thursday.isoformat(), "program": self.program.pk},
            HTTP_ACCEPT="application/pdf",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"/BaseFont /Courier", response.content)
        self.assertIn(b"/F3 8 Tf", response.content)
        attendu = ("08:00-09:30".ljust(COLONNE_CRENEAU) + "-".ljust(CELLULE) + "ALGO CM").encode()
        self.assertIn(attendu, response.content)


class ReportTestCase(ScheduleTestCase):
    def setUp(self):
        super().setUp()
        self.create()  # lundi 08:00-09:30 CM, teacher, A101
        self.create(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.room2.pk,
                    start_time="09:40", end_time="11:10")
        # Semaine universitaire complete : dimanche -> jeudi (RG-01).
        self.sunday = self.monday - timedelta(days=1)
        self.thursday = self.monday + timedelta(days=3)

    def query(self, **params):
        return {"date_from": self.sunday.isoformat(), "date_to": self.thursday.isoformat(), **params}

    def get(self, path, user=None, expect=200, **params):
        response = self.as_user(user or self.n1).get(f"{API}{path}", self.query(**params))
        self.assertEqual(response.status_code, expect, getattr(response, "data", None))
        return response

    def row(self, data, teacher):
        return next(item for item in data["results"] if item["teacher_id"] == teacher.pk)


class OccupancyReportTests(ReportTestCase):
    def test_occupancy_is_computed_from_real_sessions(self):
        data = self.get("/reports/occupancy/").data
        self.assertEqual(data["working_days"], 5)
        rows = {row["code"]: row for row in data["results"]}
        self.assertEqual(sorted(rows), ["A101", "B202"])  # AMPHI1 n'est rattache a aucune faculte
        self.assertEqual(rows["A101"]["session_count"], 1)
        self.assertEqual(rows["A101"]["booked_hours"], 1.5)
        self.assertEqual(rows["A101"]["offer_hours"], 45.0)  # 5 jours x 6 creneaux x 1,5 h
        self.assertEqual(rows["A101"]["occupancy_pct"], 3.3)
        self.assertEqual(rows["B202"]["session_count"], 1)

    def test_global_scope_includes_unassigned_rooms(self):
        rows = {row["code"]: row for row in self.get("/reports/occupancy/", user=self.n3).data["results"]}
        self.assertEqual(rows["AMPHI1"]["session_count"], 0)
        self.assertEqual(rows["AMPHI1"]["occupancy_pct"], 0.0)

    def test_department_filter(self):
        data = self.get("/reports/occupancy/", department=self.department.pk).data
        self.assertEqual(data["count"], 0)  # aucune salle affectee a ce departement

    def test_reports_are_reserved_to_admins(self):
        for user in (self.student1, self.teacher, self.support):
            self.get("/reports/occupancy/", user=user, expect=403)

    def test_period_is_required_and_bounded(self):
        self.assertEqual(self.as_user(self.n1).get(f"{API}/reports/occupancy/").status_code, 400)
        self.get("/reports/occupancy/", expect=400, date_to=(self.sunday - timedelta(days=1)).isoformat())
        self.get("/reports/occupancy/", expect=400, date_to=(self.sunday + timedelta(days=400)).isoformat())

    def test_occupancy_pdf_is_generated(self):
        response = self.get("/reports/occupancy.pdf")
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF-1.4"))
        self.assertIn(b"Plan d'occupation des salles", response.content)
        self.assertIn(b"A101", response.content)

    def test_d04_a3_support_lit_lepdf_doccupation(self):
        """CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule
        (◎) a D-04 (edition PDF), mais pas a TB-04 (tableau de bord JSON,
        deja couvert par ``test_reports_are_reserved_to_admins`` ci-dessus).
        Regression : sans le perimetre global (``_scope``), l'edition
        resterait silencieusement vide pour ce role."""
        response = self.get("/reports/occupancy.pdf", user=self.support)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn(b"Plan d'occupation des salles", response.content)
        self.assertIn(b"A101", response.content)


class WorkloadReportTests(ReportTestCase):
    def test_workload_uses_the_cdc_formula(self):
        data = self.get("/reports/workload/").data
        self.assertEqual(data["weights"], {"CM": 1.0, "TD": 1.0, "TP": 0.5})
        self.assertEqual(data["hour_factor"], 1.5)
        self.assertEqual(data["weeks"], 1.0)
        row = self.row(data, self.teacher)
        self.assertEqual((row["CM"], row["TD"], row["TP"]), (1, 0, 0))
        self.assertEqual(row["total_hours"], 1.5)  # (1 + 0 + 0) x 1,5 sur une semaine
        self.assertEqual(row["reference_hours"], 10.0)
        self.assertEqual(row["difference_hours"], -8.5)
        self.assertEqual(row["status"], "UNDERLOAD")

    def test_grade_reference_is_used_when_set(self):
        TeacherWorkloadProfile.objects.create(teacher=self.teacher, grade="PROFESSEUR", weekly_reference=8)
        row = self.row(self.get("/reports/workload/").data, self.teacher)
        self.assertEqual(row["reference_hours"], 8.0)
        self.assertEqual(row["grade_label"], "Professeur")
        self.assertEqual(row["difference_hours"], -6.5)

    def test_overload_is_detected(self):
        TeacherWorkloadProfile.objects.create(
            teacher=self.teacher, grade="VACATAIRE", weekly_reference=1, is_vacataire=True
        )
        row = self.row(self.get("/reports/workload/").data, self.teacher)
        self.assertEqual(row["status"], "OVERLOAD")
        self.assertTrue(row["is_vacataire"])

    def test_td_and_tp_are_weighted(self):
        labo = Room.objects.create(code="LABO1", name="Labo 1", capacity=30, kind="LABO", faculty=self.faculty)
        self.create(module=self.module_bd.pk, room=self.room2.pk,
                    session_type="TD", start_time="11:20", end_time="12:50")
        self.create(module=self.module_bd.pk, room=labo.pk,
                    session_type="TP", start_time="13:00", end_time="14:30")
        row = self.row(self.get("/reports/workload/").data, self.teacher)
        self.assertEqual((row["CM"], row["TD"], row["TP"]), (1, 1, 1))
        self.assertEqual(row["total_hours"], 3.75)  # (1 + 1 + 0,5) x 1,5

    def test_workload_pdf(self):
        response = self.get("/reports/workload.pdf")
        self.assertTrue(response.content.startswith(b"%PDF-1.4"))
        self.assertIn(b"Rapport hebdomadaire de charge enseignante", response.content)

    def test_d05_reste_reserve_aux_admins(self):
        """CDC §3, matrice RBAC : A3 (support ATS) n'a pas de ◎/✓ sur D-05
        (charge enseignante individuelle) ; seul le perimetre confirme par
        la matrice (EDT/EMD, salles, D-01/D-02/D-04) a ete ouvert a A3."""
        self.get("/reports/workload.pdf", user=self.support, expect=403)


class DepartmentComparisonTests(ReportTestCase):
    def test_n1_sees_only_their_department(self):
        data = self.get("/reports/departments/").data
        self.assertEqual([row["department"] for row in data["results"]], ["INFO"])
        row = data["results"][0]
        self.assertEqual(row["session_count"], 2)
        self.assertEqual(row["teacher_count"], 2)
        self.assertEqual(row["student_count"], 3)  # L1 x2 + L2 x1
        self.assertEqual(row["booked_hours"], 3.0)

    def test_n2_sees_every_department_of_the_faculty(self):
        data = self.get("/reports/departments/", user=self.n2).data
        self.assertEqual(sorted(row["department"] for row in data["results"]), ["INFO", "MATH"])

    def test_other_department_head_sees_only_their_own(self):
        data = self.get("/reports/departments/", user=self.n1_math).data
        self.assertEqual([row["department"] for row in data["results"]], ["MATH"])
        self.assertEqual(data["results"][0]["session_count"], 0)

    def test_tb05_reste_reserve_aux_admins(self):
        """CDC §3, matrice RBAC : A3 (support ATS) est ✗ (aucun acces) sur
        « Tableaux de bord », contrairement a « Editions » (◎) : TB-05 reste
        reserve a N1/N2/N3, comme TB-04 (``test_reports_are_reserved_to_admins``)."""
        self.get("/reports/departments/", user=self.support, expect=403)


class TimetablePdfTests(ReportTestCase):
    """D-01 / D-03 : « conforme a l'EDT publie » (CDC M5). Les seances sont donc
    publiees avant l'edition ; un brouillon cree ensuite ne doit pas y figurer."""

    def setUp(self):
        super().setUp()
        self.publish_all()
        # Brouillon posterieur a la publication : exclu des editions.
        self.create(module=self.module_bd.pk, teacher=self.teacher2.pk, room=self.amphi.pk,
                    session_type="TD", start_time="14:40", end_time="16:10")

    def test_pdf_per_specialty(self):
        response = self.get("/reports/timetable.pdf", program=self.program.pk)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF-1.4"))
        self.assertIn(b"Algorithmique", response.content)
        self.assertIn(b"Bases de donnees", response.content)
        self.assertIn(b"2 seance\\(s\\) publiee\\(s\\).", response.content)
        self.assertNotIn(b"BD TD", response.content)

    def test_pdf_per_teacher(self):
        response = self.get("/reports/timetable.pdf", teacher=self.teacher2.pk)
        self.assertIn(b"Bases de donnees", response.content)
        self.assertNotIn(b"Algorithmique", response.content)
        self.assertIn(b"1 seance\\(s\\) publiee\\(s\\).", response.content)
        self.assertNotIn(b"BD TD", response.content)

    def test_pdf_hors_perimetre_sans_parcours_ne_fuit_rien(self):
        response = self.get("/reports/timetable.pdf", user=self.n1_math)
        self.assertIn(b"Aucune seance publiee", response.content)
        self.assertNotIn(b"Algorithmique", response.content)

    def test_pdf_respects_the_perimeter(self):
        self.get("/reports/timetable.pdf", user=self.n1_math, expect=403, program=self.program.pk)
        self.get("/reports/timetable.pdf", user=self.student1, expect=403)

    def test_pdf_a3_support_lit_sans_perimetre(self):
        """CDC §3, matrice RBAC : A3 (support ATS) a un acces lecture seule
        (◎) a D-01 via l'endpoint HTTP, sans perimetre restreint (a la
        difference de n1_math, limite a son departement par
        ``test_pdf_respects_the_perimeter``)."""
        response = self.get("/reports/timetable.pdf", user=self.support, program=self.program.pk)
        self.assertIn(b"Algorithmique", response.content)