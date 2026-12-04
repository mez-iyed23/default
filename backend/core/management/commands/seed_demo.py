"""Jeu de donnees de demonstration commun a P1, M1, M2 et M3.

Usage ::

    python manage.py seed_demo

Scénario jury (7 minutes) :

* 1 faculte, 2 departements, 6 modules (semestre 5, niveau 3), 10 salles
  M1 (dont ``SALLE-MNT`` en maintenance : toute reservation y est refusee) ;
* 2 groupes : ``Groupe 1`` (GL301) et ``Groupe 2`` (GL302), sous-groupes
  ``G1`` / ``G2`` dans l'emploi du temps M1 ;
* un emploi du temps M1 publie par le circuit reel (demande N1, validation
  N2) : 5 series hebdomadaires sur le semestre, plus une serie GL303 en
  brouillon a publier en direct pendant la demo ;
* une feuille de presence passee avec : une absence a justifier, un etudiant
  a une absence du seuil et un justificatif en attente de decision N1 ;
* des ressources pedagogiques pour GL301.

Comptes crees (mot de passe ``demo12345``) :

====  ==================  ====================================================
Code  Matricule           Usage
====  ==================  ====================================================
A1    ETU-2026-014        Absence a justifier (Groupe 1, GL301)
A1    ETU-2026-015        A une absence du seuil d'alerte
A1    ETU-2026-021        Absence avec justificatif en attente (N1)
A1    ETU-2026-099        Groupe 2 (GL302) — refus 403 sur GL301 (R-03)
N1    N1-DEPARTEMENT      Gestion EDT, validation des justificatifs
N2    N2-FACULTE          Consultation faculte
N3    N3-RECTORAT         Autorite superieure
A3    A3-LOGISTIQUE       Support (lecture seule)
A2    ENS-0042            Enseignant de GL301
====  ==================  ====================================================

La commande est idempotente : elle peut etre relancee sans dupliquer les
donnees.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from academic_structure.models import (
    AcademicYear,
    Department,
    Faculty,
    Module,
    Program,
    Semester,
    StudentEnrollment,
    TeachingAssignment,
    TeachingUnit,
)
from access_control.models import Enrollment, ModuleGroup
from attendance.constants import (
    AbsenceState,
    AttendanceMethod,
    AttendanceStatus,
    JustificationStatus,
    SessionStatus,
)
from attendance.models import AttendanceRecord, AttendanceSession, Justification
from attendance.services.counters import recalculate
from authorization.services import assign_role, ensure_default_roles
from organization.models import ResourceCategory
from schedule.constants import PublicationStatus, RoomKind, SessionType
from schedule.constants import SessionStatus as StatutSeanceEdt
from schedule.models import Room, ScheduleSession, TimetablePublication
from schedule.publication.services import approve_publication, request_publication
from uploads.models import Resource
from versioning.services import creer_version

User = get_user_model()

MOT_DE_PASSE = "demo12345"
MODULE_CODE = "GL301"
PDF_DEMO = b"%PDF-1.4\n% Demonstration - ressource pedagogique GL301\n"

COMPTES = (
    # (matricule, prenom, nom, email, code_role, is_staff)
    ("N3-RECTORAT", "Farid", "Benali", "n3@example.com", "N3", True),
    ("N2-FACULTE", "Rachid", "Amrani", "n2@example.com", "N2", False),
    ("N1-DEPARTEMENT", "Amina", "Trabelsi", "n1@example.com", "N1", True),
    ("A3-LOGISTIQUE", "Houda", "Mansouri", "a3@example.com", "A3", False),
    ("ENS-0042", "Amine", "Cherif", "amine.cherif@example.com", "A2", False),
    ("ETU-2026-014", "Lina", "Haddad", "lina.haddad@example.com", "A1", False),
    ("ETU-2026-015", "Karim", "Bensalem", "karim.bensalem@example.com", "A1", False),
    ("ETU-2026-021", "Sami", "Bouzid", "sami.bouzid@example.com", "A1", False),
    ("ETU-2026-033", "Nora", "Kaci", "nora.kaci@example.com", "A1", False),
    ("ETU-2026-047", "Yanis", "Amrani", "yanis.amrani@example.com", "A1", False),
    ("ETU-2026-099", "Ines", "Ferhat", "ines.ferhat@example.com", "A1", False),
)

#: Creneaux de reference de la demo (debut, fin).
CRENEAUX = {
    1: ("08:30", "10:00"),
    2: ("10:15", "11:45"),
    3: ("13:30", "15:00"),
    4: ("15:15", "16:45"),
}

# 10 salles M1 ; SALLE-MNT est en maintenance (reservation refusee, 409).
SALLES = (
    ("AMPHI-B", "Amphitheatre B", "Batiment central", 180, RoomKind.AMPHI, False),
    ("AMPHI-C", "Amphitheatre C", "Batiment central", 150, RoomKind.AMPHI, False),
    ("S-101", "Salle 101", "Batiment A", 40, RoomKind.SALLE, False),
    ("S-204", "Salle 204", "Batiment B", 35, RoomKind.SALLE, False),
    ("S-205", "Salle 205", "Batiment B", 35, RoomKind.SALLE, False),
    ("S-310", "Salle 310", "Batiment B", 30, RoomKind.SALLE, False),
    ("S-311", "Salle 311", "Batiment B", 30, RoomKind.SALLE, False),
    ("LABO-1", "Laboratoire 1", "Batiment C", 24, RoomKind.LABO, False),
    ("LABO-3", "Laboratoire 3", "Batiment C", 24, RoomKind.LABO, False),
    ("SALLE-MNT", "Salle en travaux", "Batiment D", 25, RoomKind.SALLE, True),
)

#: Series hebdomadaires : (module, type, sous-groupe, salle, jour 0=lundi, creneau).
SERIES_PUBLIEES = (
    ("GL301", SessionType.CM, "", "AMPHI-B", 0, 1),
    ("GL301", SessionType.TD, "G1", "S-204", 1, 2),
    ("GL301", SessionType.TP, "G1", "LABO-3", 3, 3),
    ("GL302", SessionType.CM, "", "AMPHI-C", 2, 1),
    ("GL302", SessionType.TD, "G2", "S-205", 4, 2),
)
#: Serie laissee en brouillon : publication en direct pendant la demo.
SERIES_BROUILLON = (("GL303", SessionType.CM, "", "AMPHI-B", 3, 4),)

MODULES = (
    ("GL301", "Architecture logicielle", 6),
    ("GL302", "Bases de donnees avancees", 6),
    ("GL303", "Genie logiciel", 5),
    ("GL304", "Reseaux", 4),
    ("GL305", "Systemes d'exploitation", 5),
    ("GL306", "Intelligence artificielle", 4),
)

GROUPE_1_ETUDIANTS = (
    "ETU-2026-014",
    "ETU-2026-015",
    "ETU-2026-021",
    "ETU-2026-033",
    "ETU-2026-047",
)


class Command(BaseCommand):
    help = "Cree le jeu de demonstration unifie (comptes, EDT, presences, ressources)."

    # -- Aides --------------------------------------------------------------
    def _compte(self, matricule, prenom, nom, email, code_role, is_staff=False):
        utilisateur, cree = User.objects.get_or_create(
            matricule=matricule,
            defaults={
                "first_name": prenom,
                "last_name": nom,
                "email": email,
                "is_staff": is_staff,
            },
        )
        if cree or not utilisateur.has_usable_password():
            utilisateur.set_password(MOT_DE_PASSE)
            utilisateur.save(update_fields=["password"])
        assign_role(utilisateur, code_role)
        return utilisateur

    def _annee_academique(self):
        aujourd_hui = date.today()
        debut = aujourd_hui.year if aujourd_hui.month >= 9 else aujourd_hui.year - 1
        label = f"{debut}-{debut + 1}"
        annee, _ = AcademicYear.objects.get_or_create(
            label=label,
            defaults={
                "start_date": date(debut, 9, 1),
                "end_date": date(debut + 1, 8, 31),
                "is_current": True,
            },
        )
        return annee

    def _structure(self):
        """1 faculte, 2 departements, 1 parcours, 1 semestre (S5 = niveau 3), 6 modules."""
        annee = self._annee_academique()
        faculte, _ = Faculty.objects.get_or_create(
            code="FST", defaults={"name": "Faculte des sciences et technologies"}
        )
        departement, _ = Department.objects.get_or_create(
            faculty=faculte, code="GL", defaults={"name": "Genie logiciel"}
        )
        # Deuxieme departement (pilotage N1 distinct), sans module dans la demo.
        Department.objects.get_or_create(
            faculty=faculte, code="IA", defaults={"name": "Intelligence artificielle"}
        )
        programme, _ = Program.objects.get_or_create(
            department=departement, code="GL", defaults={"name": "Licence Genie logiciel"}
        )
        # Semestre 5 : niveau 3, comme les inscriptions et les feuilles P3 de
        # la demo (M1 deduit le niveau d'une seance du semestre du module).
        semestre, _ = Semester.objects.get_or_create(
            program=programme,
            academic_year=annee,
            number=5,
            defaults={
                "label": "Semestre 5",
                "start_date": annee.start_date,
                "end_date": date(annee.start_date.year + 1, 1, 31),
            },
        )
        ue, _ = TeachingUnit.objects.get_or_create(
            program=programme,
            code="GL3",
            defaults={"name": "Unite GL3", "credits": 30, "semester": semestre},
        )
        # Base deja peuplee (ancienne version de la demo : UE au S1) : la
        # structure existante n'est jamais modifiee, on suit son semestre.
        semestre = ue.semester
        modules = {}
        for code, nom, credits in MODULES:
            module, _ = Module.objects.get_or_create(
                teaching_unit=ue,
                code=code,
                defaults={"name": nom, "credits": credits},
            )
            modules[code] = module
        return annee, programme, semestre, modules

    def _emploi_du_temps(self, comptes, semestre, modules, enseignant):
        """Salles, series hebdomadaires et publication par le circuit reel P1."""
        faculte = semestre.program.department.faculty
        salles = {}
        for code, nom, batiment, capacite, genre, maintenance in SALLES:
            salle, cree = Room.objects.get_or_create(
                code=code,
                defaults={
                    "name": nom,
                    "building": batiment,
                    "capacity": capacite,
                    "kind": genre,
                    "faculty": faculte,
                },
            )
            if cree and maintenance:
                # Etat pilotable ensuite par N2/N3 : fixe seulement a la creation.
                salle.maintenance_start = semestre.start_date
                salle.maintenance_reason = "Travaux de mise aux normes"
                salle.save(update_fields=["maintenance_start", "maintenance_reason", "updated_at"])
            salles[code] = salle

        debut = semestre.start_date or semestre.academic_year.start_date
        fin = semestre.end_date or semestre.academic_year.end_date

        def series(definitions, statut_creation):
            for code_module, genre, groupe, salle, jour, creneau in definitions:
                heure_debut, heure_fin = CRENEAUX[creneau]
                jour_courant = debut + timedelta(days=(jour - debut.weekday()) % 7)
                while jour_courant <= fin:
                    ScheduleSession.objects.get_or_create(
                        module=modules[code_module],
                        date=jour_courant,
                        start_time=heure_debut,
                        group_label=groupe,
                        session_type=genre,
                        defaults={
                            "program": semestre.program,
                            "semester": semestre,
                            "academic_year": semestre.academic_year,
                            "level": (semestre.number + 1) // 2,
                            "end_time": heure_fin,
                            "teacher": enseignant,
                            "room": salles[salle],
                            "status": statut_creation,
                            "created_by": comptes["N1"],
                            "updated_by": comptes["N1"],
                        },
                    )
                    jour_courant += timedelta(weeks=1)

        if ScheduleSession.objects.filter(module__in=modules.values()).exists():
            # Emploi du temps deja present (relance, ou donnees reelles /
            # importees) : rien n'est ajoute sans controle de conflits.
            return
        series(SERIES_PUBLIEES, StatutSeanceEdt.DRAFT)
        publication = TimetablePublication.objects.filter(
            semester=semestre, status=PublicationStatus.PENDING
        ).first() or request_publication(
            actor=comptes["N1"], semester=semestre, comment="Emploi du temps du semestre (demo)"
        )
        approve_publication(actor=comptes["N2"], publication=publication, reason="Valide (demo)")
        series(SERIES_BROUILLON, StatutSeanceEdt.DRAFT)

    # -- Commande -----------------------------------------------------------
    @transaction.atomic
    def handle(self, *args, **options):
        ensure_default_roles()
        par_matricule = {
            matricule: self._compte(matricule, prenom, nom, email, code, is_staff)
            for matricule, prenom, nom, email, code, is_staff in COMPTES
        }
        comptes = {
            code: par_matricule[matricule]
            for matricule, _prenom, _nom, _email, code, _staff in COMPTES
        }

        annee, programme, semestre, modules = self._structure()
        module = modules[MODULE_CODE]
        enseignant = comptes["A2"]

        for code_module in ("GL301", "GL302", "GL303"):
            TeachingAssignment.objects.get_or_create(
                teacher=enseignant, module=modules[code_module], academic_year=annee
            )

        # -- Groupes : Groupe 1 (GL301) et Groupe 2 (GL302) ----------------
        groupes = {}
        for nom, code_module in (("Groupe 1", "GL301"), ("Groupe 2", "GL302")):
            groupe, _ = ModuleGroup.objects.get_or_create(
                module=modules[code_module], nom=nom
            )
            groupes[nom] = groupe
        groupe1 = groupes["Groupe 1"]
        groupe2 = groupes["Groupe 2"]

        etudiants_g1 = [par_matricule[matricule] for matricule in GROUPE_1_ETUDIANTS]
        etudiant_g2 = par_matricule["ETU-2026-099"]
        tous_les_etudiants = [*etudiants_g1, etudiant_g2]

        for etudiant in tous_les_etudiants:
            StudentEnrollment.objects.get_or_create(
                student=etudiant,
                program=programme,
                academic_year=annee,
                defaults={"level": 3},
            )
        for etudiant in etudiants_g1:
            Enrollment.objects.get_or_create(etudiant=etudiant, groupe=groupe1)
        Enrollment.objects.get_or_create(etudiant=etudiant_g2, groupe=groupe2)

        # -- M1 : emploi du temps (module ``schedule``) ---------------------
        self._emploi_du_temps(comptes, semestre, modules, enseignant)

        # -- M2 : feuille de presence + justificatif ------------------------
        roster = [
            {
                "id": etudiant.pk,
                "matricule": etudiant.matricule,
                "name": etudiant.get_full_name(),
            }
            for etudiant in etudiants_g1
        ]
        aujourd_hui = timezone.localdate()
        feuille, _ = AttendanceSession.objects.get_or_create(
            module=module,
            program=programme,
            level=3,
            academic_year=annee,
            session_date=aujourd_hui - timedelta(days=7),
            slot="TD mardi 10:15",
            defaults={
                "teacher": enseignant,
                "method": AttendanceMethod.MANUAL,
                "status": SessionStatus.CLOSED,
                "roster": roster,
                "closed_at": timezone.now(),
            },
        )

        # Scenario : 014 et 015 absents sans justificatif (seuil a 2), 021
        # absent avec justificatif en attente, les autres presents.
        absents = {"ETU-2026-014", "ETU-2026-015", "ETU-2026-021"}
        for etudiant in etudiants_g1:
            absent = etudiant.matricule in absents
            AttendanceRecord.objects.get_or_create(
                attendance_session=feuille,
                student=etudiant,
                defaults={
                    "matricule": etudiant.matricule,
                    "student_name": etudiant.get_full_name(),
                    "status": AttendanceStatus.ABSENT if absent else AttendanceStatus.PRESENT,
                    "method": AttendanceMethod.MANUAL,
                    "absence_state": AbsenceState.PENDING if absent else AbsenceState.NONE,
                    "marked_by": enseignant,
                },
            )

        record_absent = AttendanceRecord.objects.filter(
            attendance_session=feuille,
            student__matricule="ETU-2026-021",
        ).first()
        if record_absent is not None:
            Justification.objects.get_or_create(
                record=record_absent,
                defaults={
                    "student": record_absent.student,
                    "reason": "Certificat medical — grippe",
                    "status": JustificationStatus.PENDING,
                    "deadline_at": timezone.now() + timedelta(days=7),
                },
            )

        # Compteurs et taux d'absenteisme a jour des le seed (P-04).
        for etudiant in etudiants_g1:
            recalculate(etudiant.pk, module.pk)

        AttendanceSession.objects.get_or_create(
            module=module,
            program=programme,
            level=3,
            academic_year=annee,
            session_date=aujourd_hui,
            slot="TD mardi 10:15",
            defaults={
                "teacher": enseignant,
                "method": AttendanceMethod.QR,
                "status": SessionStatus.OPEN,
                "roster": roster,
            },
        )

        # -- M3 : ressources pedagogiques -----------------------------------
        cours = ResourceCategory.objects.get(code=ResourceCategory.Code.COURS)
        td = ResourceCategory.objects.get(code=ResourceCategory.Code.TD)
        annales = ResourceCategory.objects.get(code=ResourceCategory.Code.ANNALES)
        ressources = (
            (
                "Chapitre 1 — Architecture en couches",
                cours,
                True,
                "Support de cours introductif.",
                None,
                "Version initiale",
            ),
            (
                "Corrigé TD 1 (programmé)",
                td,
                False,
                "Correction detaillee des exercices, publication differee.",
                timezone.now() + timedelta(days=3),
                "Version initiale programmée",
            ),
            (
                "Annales 2025 — examen final",
                annales,
                False,
                "Sujet de l'examen de l'an dernier.",
                None,
                "Version initiale",
            ),
        )
        for titre, categorie, epingle, description, disponibilite, note in ressources:
            resource, cree = Resource.objects.get_or_create(
                titre=titre,
                module=module,
                defaults={
                    "description": description,
                    "categorie": categorie,
                    "uploaded_by": enseignant,
                    "est_epingle": epingle,
                    "disponible_a_partir_de": disponibilite,
                },
            )
            if cree and not resource.versions.exists():
                creer_version(
                    resource,
                    ContentFile(
                        PDF_DEMO,
                        name=f"{resource.pk}-demo.pdf",
                    ),
                    enseignant,
                    note_version=note,
                )

        self.stdout.write(self.style.SUCCESS("Jeu de demonstration pret."))
        self.stdout.write(
            f"  Faculte       : {Faculty.objects.count()} · departements : {Department.objects.count()}"
        )
        self.stdout.write(
            f"  Modules       : {Module.objects.count()} · salles : {Room.objects.count()}"
        )
        self.stdout.write(
            f"  Groupes       : {groupe1.nom} (GL301) et {groupe2.nom} (GL302)"
        )
        self.stdout.write(
            "  Emploi du temps : "
            f"{ScheduleSession.objects.filter(semester=semestre, status=StatutSeanceEdt.PUBLISHED).count()} seances "
            "publiees, "
            f"{ScheduleSession.objects.filter(semester=semestre, status=StatutSeanceEdt.DRAFT).count()} en brouillon"
        )
        self.stdout.write(f"  Presences     : {AttendanceSession.objects.count()} feuilles")
        self.stdout.write(f"  Ressources    : {Resource.objects.count()} ressources")
        self.stdout.write("  Comptes (mot de passe %s) :" % MOT_DE_PASSE)
        for matricule, prenom, nom, _email, code, _staff in COMPTES:
            self.stdout.write(f"    {code:<2} {matricule:<14} {prenom} {nom}")
