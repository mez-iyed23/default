"""Tests d'acceptation du kit de démonstration officiel CDC §7.

Chaque test vérifie une donnée réellement présente en base **et** le service
métier qui la consomme (conflits, compteurs, alertes, permissions), afin de
prouver que les 11 étapes du scénario de démonstration sont réalisables sur des
données réelles et non sur des valeurs codées en dur.

Exécution (base SQLite isolée, créée et détruite par Django) ::

    DB_ENGINE=sqlite ../.venv/Scripts/python.exe manage.py test core.tests_demo_kit -v 2
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from academic_structure.models import (
    AcademicYear,
    DebtEnrollment,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    StudentEnrollment,
)
from attendance.constants import AbsenceState, SessionStatus as StatutFeuille
from attendance.services.attendance import AttendanceWindowClosed, ensure_attendance_window
from attendance.models import (
    AbsenceCounter,
    AttendanceAlert,
    AttendanceRecord,
    AttendanceSession,
    ModuleAbsencePolicy,
)
from charges.models import (
    CampaignStatus,
    ChargeProposal,
    TeacherWish,
    TeachingNeed,
    WishCampaign,
    WishStatus,
)
from schedule.calendar.services import is_blocked, slot_grid
from schedule.conflict_detection.services import conflict_report, find_warnings
from schedule.constants import CalendarKind, SessionStatus, SessionType
from schedule.models import (
    AcademicCalendarEntry,
    ExamSession,
    Room,
    ScheduleSession,
    TeacherAbsence,
)
from schedule.permissions import admin_program_ids
from schedule.sessions.services import validate_room
from schedule.teacher_absences.services import detect_presumed_absences

User = get_user_model()
MOT_DE_PASSE = "demo12345"


def _creer_kit():
    """Exécute la commande de seed en silence."""
    call_command("seed_demo", stdout=StringIO())


class DemoKitTestCase(TestCase):
    """Socle commun : le kit est créé une seule fois pour la classe."""

    @classmethod
    def setUpTestData(cls):
        _creer_kit()

    def setUp(self):
        cache.clear()

    # -- Aides ---------------------------------------------------------------
    def _login(self, matricule, mot_de_passe=MOT_DE_PASSE):
        client = APIClient()
        reponse = client.post(
            "/api/v1/auth/login/",
            {"matricule": matricule, "password": mot_de_passe},
            format="json",
        )
        self.assertEqual(reponse.status_code, 200, reponse.content)
        client.credentials(HTTP_AUTHORIZATION=f"Token {reponse.json()['token']}")
        return client

    # =====================================================================
    # 1. Structure académique (kit §7)
    # =====================================================================
    def test_referentiel_et_structure(self):
        self.assertGreaterEqual(Faculty.objects.count(), 8)
        self.assertEqual(
            set(Department.objects.values_list("code", flat=True)).issuperset({"GL", "IA"}), True
        )
        self.assertEqual(
            set(Program.objects.values_list("code", flat=True)),
            {"GL", "SI", "IA", "DS"},
        )
        modules = set(Module.objects.values_list("code", flat=True))
        self.assertTrue({"GL301", "GL302", "GL303", "GL304", "GL305", "GL306"} <= modules)
        self.assertTrue({"IA301", "IA302", "IA303"} <= modules)
        self.assertEqual(Room.objects.count(), 12)
        self.assertTrue(Room.objects.filter(code="SALLE-MNT").exists())
        self.assertTrue(Room.objects.get(code="SALLE-MNT").under_maintenance(date(2026, 11, 3)))
        # Les salles ne sont pas encore attribuées : N2 le fait pendant la démo.
        self.assertFalse(Room.objects.exclude(department=None).exists())

    def test_sections_et_groupes(self):
        """2 sections de 3 groupes par spécialité, ~30 étudiants par groupe."""
        annee = AcademicYear.objects.get(label="2026-2027")
        for programme in Program.objects.all():
            for niveau in (3, 4):
                effectif = StudentEnrollment.objects.filter(
                    program=programme, academic_year=annee, level=niveau
                ).count()
                self.assertEqual(effectif, 90, f"{programme.code} niveau {niveau}")
        self.assertEqual(
            StudentEnrollment.objects.filter(academic_year=annee).count(), 720
        )

    def test_calendrier_universitaire(self):
        annee = AcademicYear.objects.get(label="2026-2027")
        entrees = AcademicCalendarEntry.objects.filter(academic_year=annee)
        conges = entrees.filter(kind=CalendarKind.HOLIDAY).order_by("start_date")
        self.assertEqual(conges.count(), 2)
        # Les 2 jours fériés tombent dans les 6 premières semaines.
        limite = date(2026, 9, 6) + timedelta(weeks=6)
        for conge in conges:
            self.assertLess(conge.start_date, limite)
        self.assertTrue(entrees.filter(kind=CalendarKind.VACATION).exists())
        self.assertTrue(entrees.filter(kind=CalendarKind.RAMADAN, blocks_sessions=False).exists())
        self.assertTrue(entrees.filter(kind=CalendarKind.EXAM).exists())

    # =====================================================================
    # 2. M0 — campagne, besoins, vœux (étapes 2 et 3)
    # =====================================================================
    def test_campagne_de_voeux_complete(self):
        campagne = WishCampaign.objects.get(department__code="GL")
        self.assertEqual(campagne.status, CampaignStatus.OPEN)
        self.assertGreater(campagne.closes_at, campagne.opens_at)
        fiches = TeacherWish.objects.filter(campaign=campagne)
        self.assertEqual(fiches.filter(status=WishStatus.SUBMITTED).count(), 5)
        for fiche in fiches.filter(status=WishStatus.SUBMITTED):
            self.assertGreaterEqual(fiche.choices.count(), 3, fiche.teacher.matricule)
            self.assertEqual(
                sorted(fiche.choices.values_list("rank", flat=True)),
                list(range(1, fiche.choices.count() + 1)),
            )
        # 7 fiches déposées sur 8 permanents, un retardataire.
        self.assertEqual(
            TeacherWish.objects.filter(status=WishStatus.SUBMITTED).count(), 7
        )
        self.assertFalse(
            TeacherWish.objects.filter(teacher__matricule="ENS-0047").exists()
        )
        # Au moins un besoin qu'aucun vœu ne couvre.
        couverts = set(
            TeacherWish.objects.filter(status=WishStatus.SUBMITTED).values_list(
                "choices__module__code", "choices__session_type"
            )
        )
        besoins = set(campagne.needs.values_list("module__code", "session_type"))
        self.assertIn(("GL306", SessionType.TP), besoins - couverts)
        # Vacataire disponible pour l'affectation directe (RG-22).
        vacataire = User.objects.get(matricule="VAC-0011")
        self.assertTrue(vacataire.workload_profile.is_vacataire)

    def test_politique_absence_matire_non_comptee(self):
        politique = ModuleAbsencePolicy.objects.get(module__code="GL304")
        self.assertFalse(politique.counts_toward_threshold)
        self.assertFalse(politique.cm_counted)
        self.assertEqual(politique.threshold, 5)

    # =====================================================================
    # 3. M1 — EDT, 5 conflits, capacité et type de salle (étape 4)
    # =====================================================================
    def test_cinq_conflits_reels_detectes(self):
        programme = Program.objects.get(code="GL")
        rapport = conflict_report(ScheduleSession.objects.filter(semester__program=programme))
        self.assertEqual(rapport["conflict_count"], 5, rapport)
        types = {type_conflit for ligne in rapport["conflicts"] for type_conflit in ligne["types"]}
        self.assertTrue({"teacher", "room", "group"} <= types, types)
        # Aucun conflit n'est stocké « en dur » : chaque ligne oppose deux séances.
        for ligne in rapport["conflicts"]:
            self.assertEqual(len(ligne["sessions"]), 2)
            self.assertNotEqual(
                ligne["sessions"][0]["session_id"], ligne["sessions"][1]["session_id"]
            )

    def test_conflit_capacite_et_type_refuses_par_le_service(self):
        """Les deux conflits non liés au chevauchement sont refusés par RG-07."""
        cm = ScheduleSession.objects.get(
            module__code="GL305", session_type=SessionType.CM, room__code="AMPHI-D"
        )
        cohorte = StudentEnrollment.objects.filter(
            program=cm.program, level=cm.level, academic_year=cm.academic_year
        ).count()
        with self.assertRaises(ValidationError):
            validate_room(
                cm.room,
                [cm.date],
                program=cm.program,
                session_type=cm.session_type,
                headcount=cohorte,
            )
        tp = ScheduleSession.objects.get(
            module__code="GL305", session_type=SessionType.TP, room__code="S-101"
        )
        with self.assertRaises(ValidationError):
            validate_room(tp.room, [tp.date], program=tp.program, session_type=tp.session_type)

    def test_edt_brouillon_et_historique_publie(self):
        programme = Program.objects.get(code="GL")
        semestre = Semester.objects.get(program=programme, number=5)
        brouillons = ScheduleSession.objects.filter(
            semester=semestre, status=SessionStatus.DRAFT
        )
        publiees = ScheduleSession.objects.filter(
            semester=semestre, status=SessionStatus.PUBLISHED
        )
        self.assertGreater(brouillons.count(), 0)
        self.assertGreater(publiees.count(), 0)
        # Aucune séance datée un jour férié ou pendant les vacances (RG-20).
        for entree in AcademicCalendarEntry.objects.filter(blocks_sessions=True):
            self.assertFalse(
                ScheduleSession.objects.filter(
                    semester=semestre,
                    date__gte=entree.start_date,
                    date__lte=entree.end_date,
                ).exists(),
                entree.label,
            )
        # Pendant le Ramadan, les séances suivent la grille Ramadan.
        ramadan = AcademicCalendarEntry.objects.get(kind=CalendarKind.RAMADAN)
        session_ramadan = ScheduleSession.objects.filter(
            semester=semestre, date__gte=ramadan.start_date, date__lte=ramadan.end_date
        ).first()
        self.assertIsNotNone(session_ramadan)
        self.assertLessEqual(
            session_ramadan.end_time.hour * 60 + session_ramadan.end_time.minute,
            18 * 60,
        )

    # =====================================================================
    # 4. RG-21 — étudiants endettés (étapes 4 et 5)
    # =====================================================================
    def test_trois_etudiants_endettes(self):
        dettes = DebtEnrollment.objects.all()
        self.assertEqual(dettes.count(), 3)
        for dette in dettes:
            self.assertEqual(dette.academic_year.label, "2026-2027")
            self.assertEqual(dette.original_program.department.code, "GL")
            self.assertTrue(
                StudentEnrollment.objects.filter(
                    student=dette.student,
                    program=dette.original_program,
                    level=dette.original_level,
                ).exists()
            )
        self.assertTrue(
            DebtEnrollment.objects.filter(
                student__matricule="ETU-2026-099", module__code="GL301"
            ).exists()
        )

    def test_avertissement_chevauchement_dette(self):
        """RG-21 : le service signale l'étudiant endetté en chevauchement."""
        seance = (
            ScheduleSession.objects.filter(
                module__code="GL301", session_type=SessionType.TD, group_label="G1"
            )
            .order_by("date")
            .first()
        )
        avertissements = find_warnings(
            day=seance.date,
            start=seance.start_time,
            end=seance.end_time,
            teacher_id=seance.teacher_id,
            program_id=seance.program_id,
            level=seance.level,
            academic_year_id=seance.academic_year_id,
            group_label=seance.group_label,
            session_type=seance.session_type,
            module_id=seance.module_id,
            exclude_ids=[seance.pk],
        )
        codes = {item["code"] for item in avertissements}
        self.assertIn("DEBT_OVERLAP", codes)
        detail = next(item for item in avertissements if item["code"] == "DEBT_OVERLAP")
        self.assertIn("ETU-2026-099", detail["details"]["students"])

    # =====================================================================
    # 5. M2 — historique d'appels, compteurs, alertes (étapes 7 et 8)
    # =====================================================================
    def test_compteurs_du_kit(self):
        attendus = {
            "ETU-2026-014": ("GL301", 4),
            "ETU-2026-015": ("GL301", 5),
            "ETU-2026-021": ("GL301", 6),
            "ETU-2026-033": ("GL304", 7),
        }
        for matricule, (code_module, attendu) in attendus.items():
            compteur = AbsenceCounter.objects.get(
                student__matricule=matricule, module__code=code_module
            )
            self.assertEqual(compteur.unjustified_count, attendu, matricule)
        # Matière non comptée : 7 absences mais 0 retenue pour le seuil.
        self.assertEqual(
            AbsenceCounter.objects.get(
                student__matricule="ETU-2026-033", module__code="GL304"
            ).counted_unjustified_count,
            0,
        )
        # 3 des 6 absences en CM : seules les 3 de TD comptent.
        compteur = AbsenceCounter.objects.get(
            student__matricule="ETU-2026-047", module__code="GL302"
        )
        self.assertEqual(compteur.unjustified_count, 6)
        self.assertEqual(compteur.counted_unjustified_count, 3)

    def test_alertes_coherentes_avec_les_compteurs(self):
        alertes = AttendanceAlert.objects.filter(module__code="GL301")
        self.assertFalse(alertes.filter(student__matricule="ETU-2026-014").exists())
        self.assertTrue(
            alertes.filter(
                student__matricule="ETU-2026-015",
                level="UNJUSTIFIED_WARNING",
            ).exists()
        )
        self.assertTrue(
            alertes.filter(
                student__matricule="ETU-2026-021",
                level="UNJUSTIFIED_ALERT",
                audience="DEPARTMENT",
            ).exists()
        )

    def test_seance_du_jour_prete_sans_feuille_preouverte(self):
        """I1 : séance en direct sur un créneau réel ; l'enseignant ouvre l'appel (RG-09)."""
        seance = ScheduleSession.objects.get(notes="KIT:LIVE")
        self.assertEqual(seance.status, SessionStatus.PUBLISHED)
        self.assertFalse(
            AttendanceSession.objects.filter(timetable_session_id=seance.pk).exists()
        )
        grille = slot_grid(seance.date)
        self.assertIn(
            seance.start_time.isoformat(timespec="minutes"),
            {item["start"] for item in grille},
        )
        debut = timezone.make_aware(datetime.combine(seance.date, seance.start_time))
        ensure_attendance_window(debut, now=debut + timedelta(minutes=10))
        with self.assertRaises(AttendanceWindowClosed):
            ensure_attendance_window(debut, now=debut + timedelta(minutes=16))

    def test_absence_enseignant_presumee_detectee(self):
        seance = ScheduleSession.objects.get(notes="KIT:ABSENCE")
        self.assertEqual(seance.status, SessionStatus.PUBLISHED)
        self.assertFalse(
            AttendanceSession.objects.filter(timetable_session_id=seance.pk).exists()
        )
        directe = ScheduleSession.objects.get(notes="KIT:LIVE")
        creees = detect_presumed_absences(
            now=timezone.make_aware(datetime.combine(directe.date, directe.start_time))
        )
        self.assertTrue(
            any(absence.session_id == seance.pk for absence in creees),
            [absence.session_id for absence in creees],
        )

    def test_justificatif_en_attente_pour_n1(self):
        self.assertTrue(
            AttendanceRecord.objects.filter(justification__status="PENDING").exists()
        )

    # =====================================================================
    # 6. M1 — EMD (étape 10)
    # =====================================================================
    def test_emd_publies_sur_la_periode(self):
        emds = ExamSession.objects.filter(academic_year__label="2026-2027")
        self.assertEqual(emds.count(), 2)
        periode = AcademicCalendarEntry.objects.get(kind=CalendarKind.EXAM)
        for emd in emds:
            self.assertEqual(emd.status, SessionStatus.PUBLISHED)
            self.assertTrue(periode.start_date <= emd.date <= periode.end_date)
            self.assertEqual(emd.program.department.code, "GL")

    # =====================================================================
    # 7. Authentification et droits réels (étapes 1 à 11)
    # =====================================================================
    def test_comptes_de_demo_authentifies(self):
        for matricule, role in (
            ("N1-DEPARTEMENT", "N1"),
            ("N2-FACULTE", "N2"),
            ("N3-RECTORAT", "N3"),
            ("N1-IA-DEPARTEMENT", "N1"),
            ("ENS-0042", "A2"),
            ("ETU-2026-014", "A1"),
        ):
            client = self._login(matricule)
            profil = client.get("/api/v1/auth/me/")
            self.assertEqual(profil.status_code, 200, matricule)
            donnees = profil.json()
            roles = donnees.get("roles") or [
                item.get("role") or item.get("code")
                for item in donnees.get("role_assignments", [])
            ]
            self.assertTrue(
                role in roles or role in str(donnees), f"{matricule}: {donnees}"
            )
        # Un mauvais mot de passe est refusé.
        client = APIClient()
        reponse = client.post(
            "/api/v1/auth/login/",
            {"matricule": "N1-DEPARTEMENT", "password": "mauvais"},
            format="json",
        )
        self.assertEqual(reponse.status_code, 401)

    def test_portee_des_chefs_de_departement(self):
        gl = User.objects.get(matricule="N1-DEPARTEMENT")
        ia = User.objects.get(matricule="N1-IA-DEPARTEMENT")
        parcours_gl = set(admin_program_ids(gl))
        parcours_ia = set(admin_program_ids(ia))
        self.assertEqual(parcours_gl, {Program.objects.get(code="GL").pk, Program.objects.get(code="SI").pk})
        self.assertEqual(parcours_ia, {Program.objects.get(code="IA").pk, Program.objects.get(code="DS").pk})
        self.assertFalse(parcours_gl & parcours_ia)
        # Le second chef ne peut pas piloter la campagne du département GL.
        campagne = WishCampaign.objects.get(department__code="GL")
        client = self._login("N1-IA-DEPARTEMENT")
        reponse = client.get(f"/api/v1/charges/campaigns/{campagne.pk}/dashboard/")
        # Hors portée : la campagne n'est pas visible (403 ou 404 selon la vue).
        self.assertIn(reponse.status_code, (403, 404), reponse.content)

    # =====================================================================
    # 8. Le frontend récupère les données réelles par l'API
    # =====================================================================
    def test_api_charges(self):
        client = self._login("N1-DEPARTEMENT")
        reponse = client.get("/api/v1/charges/campaigns/")
        self.assertEqual(reponse.status_code, 200)
        corps = reponse.json()
        lignes = corps["results"] if isinstance(corps, dict) and "results" in corps else corps
        self.assertTrue(len(lignes) >= 1)
        campagne = WishCampaign.objects.get(department__code="GL")
        detail = client.get(f"/api/v1/charges/campaigns/{campagne.pk}/dashboard/")
        self.assertEqual(detail.status_code, 200)
        self.assertGreaterEqual(detail.json()["submitted_count"], 5)

    def test_api_conflits(self):
        client = self._login("N1-DEPARTEMENT")
        # Le rapport est limité à 120 jours : on cible la fenêtre des conflits.
        aujourd_hui = date.today()
        reponse = client.get(
            "/api/v1/schedule/conflicts/report/",
            {
                "date_from": aujourd_hui.isoformat(),
                "date_to": (aujourd_hui + timedelta(days=14)).isoformat(),
            },
        )
        self.assertEqual(reponse.status_code, 200, reponse.content)
        corps = reponse.json()
        self.assertEqual(len(corps["conflicts"]), 5, corps.get("conflict_count"))

    def test_api_presences_et_notifications(self):
        client = self._login("N1-DEPARTEMENT")
        feuilles = client.get("/api/v1/presences/sessions/")
        self.assertEqual(feuilles.status_code, 200)
        corps = feuilles.json()
        lignes = corps["results"] if isinstance(corps, dict) and "results" in corps else corps
        self.assertGreaterEqual(len(lignes), 1)
        notifications = client.get("/api/v1/notifications/")
        self.assertEqual(notifications.status_code, 200)
        corps = notifications.json()
        lignes = corps["results"] if isinstance(corps, dict) and "results" in corps else corps
        self.assertGreaterEqual(len(lignes), 1)

    def test_api_etudiant_voit_ses_compteurs(self):
        client = self._login("ETU-2026-014")
        reponse = client.get("/api/v1/presences/me/absences/")
        self.assertEqual(reponse.status_code, 200, reponse.content)


class DemoKitIdempotenceTest(TestCase):
    """Relancer la commande ne duplique rien et ne touche pas aux données non-démo."""

    def test_idempotence(self):
        _creer_kit()
        compteurs_avant = {
            "users": User.objects.count(),
            "students": StudentEnrollment.objects.count(),
            "sessions": ScheduleSession.objects.count(),
            "sheets": AttendanceSession.objects.count(),
            "records": AttendanceRecord.objects.count(),
            "campaigns": WishCampaign.objects.count(),
            "wishes": TeacherWish.objects.count(),
            "needs": TeachingNeed.objects.count(),
            "debts": DebtEnrollment.objects.count(),
            "exams": ExamSession.objects.count(),
            "alerts": AttendanceAlert.objects.count(),
            "rooms": Room.objects.count(),
            "modules": Module.objects.count(),
            "proposals": ChargeProposal.objects.count(),
        }
        _creer_kit()
        compteurs_apres = {
            "users": User.objects.count(),
            "students": StudentEnrollment.objects.count(),
            "sessions": ScheduleSession.objects.count(),
            "sheets": AttendanceSession.objects.count(),
            "records": AttendanceRecord.objects.count(),
            "campaigns": WishCampaign.objects.count(),
            "wishes": TeacherWish.objects.count(),
            "needs": TeachingNeed.objects.count(),
            "debts": DebtEnrollment.objects.count(),
            "exams": ExamSession.objects.count(),
            "alerts": AttendanceAlert.objects.count(),
            "rooms": Room.objects.count(),
            "modules": Module.objects.count(),
            "proposals": ChargeProposal.objects.count(),
        }
        self.assertEqual(compteurs_avant, compteurs_apres)

    def test_donnees_non_demo_preservees(self):
        sentinelle = Faculty.objects.create(code="ZZZ", name="Faculté hors démonstration")
        utilisateur = User.objects.create_user(
            matricule="REEL-0001", password="motdepasse-reel", email="reel@univ.tn"
        )
        _creer_kit()
        sentinelle.refresh_from_db()
        utilisateur.refresh_from_db()
        self.assertEqual(sentinelle.name, "Faculté hors démonstration")
        self.assertEqual(utilisateur.email, "reel@univ.tn")
        self.assertTrue(utilisateur.check_password("motdepasse-reel"))

    def test_collision_sur_un_compte_existant_refusee(self):
        User.objects.create_user(
            matricule="N1-DEPARTEMENT",
            password="autre",
            email="pas-le-demo@univ.tn",
            first_name="Autre",
        )
        with self.assertRaises(CommandError):
            _creer_kit()


class DemoKitClockTests(TestCase):
    """I1 — ancre déterministe : calendrier réel, grille réelle, idempotence."""

    def _seed(self, ancre=None):
        args = ["seed_demo"]
        if ancre is not None:
            args += ["--anchor", ancre]
        call_command(*args, stdout=StringIO())

    def test_jour_ferie_reporte_au_jour_enseignant_suivant(self):
        self._seed("2026-10-12T12:45")  # 12 et 13 octobre fériés
        self.assertEqual(
            ScheduleSession.objects.get(notes="KIT:LIVE").date, date(2026, 10, 14)
        )

    def test_seance_sur_creneau_reel_et_hors_pause(self):
        self._seed("2026-10-12T12:45")
        seance = ScheduleSession.objects.get(notes="KIT:LIVE")
        absence = ScheduleSession.objects.get(notes="KIT:ABSENCE")
        self.assertEqual((seance.start_time, seance.end_time), (time(13, 0), time(14, 30)))
        self.assertEqual((absence.start_time, absence.end_time), (time(11, 20), time(12, 50)))
        self.assertLessEqual(absence.end_time, time(12, 50))  # ne chevauche pas la pause
        self.assertLess(absence.start_time, seance.start_time)

    def test_jamais_un_jour_bloque(self):
        self._seed("2026-12-05T09:00")  # un samedi
        seance = ScheduleSession.objects.get(notes="KIT:LIVE")
        self.assertNotIn(seance.date.weekday(), (4, 5))
        self.assertFalse(is_blocked(seance.date))

    def test_rejeu_deux_minutes_plus_tard_sans_doublon(self):
        self._seed("2026-10-12T12:45")
        avant = (
            ScheduleSession.objects.count(),
            AttendanceSession.objects.count(),
            AttendanceRecord.objects.count(),
            AttendanceAlert.objects.count(),
        )
        cle = ScheduleSession.objects.get(notes="KIT:LIVE").pk
        self._seed("2026-10-12T12:47")
        apres = (
            ScheduleSession.objects.count(),
            AttendanceSession.objects.count(),
            AttendanceRecord.objects.count(),
            AttendanceAlert.objects.count(),
        )
        self.assertEqual(avant, apres)
        self.assertEqual(ScheduleSession.objects.get(notes="KIT:LIVE").pk, cle)

    def test_donnees_utilisateur_preservees_par_rejeu(self):
        self._seed("2026-10-12T12:45")
        sentinelle = Faculty.objects.create(code="ZZZ", name="Faculté hors démonstration")
        self._seed("2026-10-12T12:47")
        sentinelle.refresh_from_db()
        self.assertEqual(sentinelle.code, "ZZZ")

    def test_rg09_inchangee_sur_le_slot_du_kit(self):
        self._seed("2026-10-12T12:45")
        seance = ScheduleSession.objects.get(notes="KIT:LIVE")
        debut = timezone.make_aware(datetime.combine(seance.date, seance.start_time))
        ensure_attendance_window(debut, now=debut + timedelta(minutes=10))
        with self.assertRaises(AttendanceWindowClosed):
            ensure_attendance_window(debut, now=debut + timedelta(minutes=16))

    def test_absence_presumee_sur_le_creneau_precedent(self):
        self._seed("2026-10-12T12:45")
        seance = ScheduleSession.objects.get(notes="KIT:LIVE")
        moment = timezone.make_aware(datetime.combine(seance.date, seance.start_time))
        detect_presumed_absences(now=moment)
        absence = ScheduleSession.objects.get(notes="KIT:ABSENCE")
        self.assertTrue(TeacherAbsence.objects.filter(session=absence).exists())
