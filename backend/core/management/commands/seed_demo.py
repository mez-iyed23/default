"""Jeu de donnees de demonstration commun a P1, M1, M2 et M3.

Usage ::

    python manage.py seed_demo

Scénario jury (7 minutes) :

* 1 faculte, 2 departements, 6 modules, 10 salles (dont ``SALLE-MNT`` en
  maintenance pour le controle R13 / E-03) ;
* 2 groupes : ``Groupe 1`` (GL301) et ``Groupe 2`` (GL302) ;
* un emploi du temps valide (N1), a publier en direct pendant la demo ;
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
from timetable.models import (
    Creneau,
    EmploiDuTemps,
    Salle,
    Seance,
    Semestre as SemestreEDT,
    StatutEmploiDuTemps,
    StatutSalle,
    StatutSeance,
    TypeSeance,
)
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

CRENEAUX = (
    (1, "08:30", "10:00"),
    (2, "10:15", "11:45"),
    (3, "13:30", "15:00"),
    (4, "15:15", "16:45"),
)

# 10 salles du referentiel ; SALLE-MNT est en maintenance (controle R13).
SALLES = (
    ("AMPHI-B", "Batiment central", 180, "Projecteur", StatutSalle.DISPONIBLE),
    ("AMPHI-C", "Batiment central", 150, "Projecteur", StatutSalle.DISPONIBLE),
    ("S-101", "Batiment A", 40, "Tableau", StatutSalle.DISPONIBLE),
    ("S-204", "Batiment B", 35, "Projecteur", StatutSalle.DISPONIBLE),
    ("S-205", "Batiment B", 35, "Projecteur", StatutSalle.DISPONIBLE),
    ("S-310", "Batiment B", 30, "Tableau", StatutSalle.DISPONIBLE),
    ("S-311", "Batiment B", 30, "Tableau", StatutSalle.DISPONIBLE),
    ("LABO-1", "Batiment C", 24, "24 postes", StatutSalle.DISPONIBLE),
    ("LABO-3", "Batiment C", 24, "24 postes", StatutSalle.DISPONIBLE),
    ("SALLE-MNT", "Batiment D", 25, "En travaux", StatutSalle.MAINTENANCE),
)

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
        """1 faculte, 2 departements, 1 parcours, 1 semestre, 6 modules."""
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
        semestre, _ = Semester.objects.get_or_create(
            program=programme,
            academic_year=annee,
            number=1,
            defaults={"label": "Semestre 1"},
        )
        ue, _ = TeachingUnit.objects.get_or_create(
            program=programme,
            semester=semestre,
            code="GL3",
            defaults={"name": "Unite GL3", "credits": 30},
        )
        modules = {}
        for code, nom, credits in MODULES:
            module, _ = Module.objects.get_or_create(
                teaching_unit=ue,
                code=code,
                defaults={"name": nom, "credits": credits},
            )
            modules[code] = module
        return annee, programme, modules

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

        annee, programme, modules = self._structure()
        module = modules[MODULE_CODE]
        enseignant = comptes["A2"]

        TeachingAssignment.objects.get_or_create(
            teacher=enseignant, module=module, academic_year=annee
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

        # -- M1 : emploi du temps ------------------------------------------
        debut = annee.start_date
        semestre_edt, _ = SemestreEDT.objects.get_or_create(
            code="S1",
            annee_universitaire=annee.label,
            defaults={
                "libelle": f"Semestre 1 — {annee.label}",
                "date_debut": debut,
                "date_fin": date(debut.year + 1, 1, 31),
            },
        )
        creneaux = {}
        for ordre, heure_debut, heure_fin in CRENEAUX:
            creneau, _ = Creneau.objects.get_or_create(
                ordre=ordre,
                defaults={"heure_debut": heure_debut, "heure_fin": heure_fin},
            )
            creneaux[ordre] = creneau
        salles = {}
        for code, batiment, capacite, equipement, statut in SALLES:
            salle, _ = Salle.objects.get_or_create(
                code=code,
                defaults={
                    "batiment": batiment,
                    "capacite": capacite,
                    "equipement": equipement,
                    "statut": statut,
                },
            )
            # Le statut R13 reste pilotable : on ne l'ecrase qu'a la creation.
            salles[code] = salle

        emploi, _ = EmploiDuTemps.objects.get_or_create(
            semestre=semestre_edt,
            defaults={
                "statut": StatutEmploiDuTemps.VALIDEE,
                "valide_par": comptes["N1"],
                "valide_le": timezone.now(),
            },
        )
        if emploi.statut == StatutEmploiDuTemps.BROUILLON:
            emploi.statut = StatutEmploiDuTemps.VALIDEE
            emploi.valide_par = comptes["N1"]
            emploi.valide_le = timezone.now()
            emploi.save(update_fields=["statut", "valide_par", "valide_le", "updated_at"])

        seances = (
            (TypeSeance.CM, module, None, "AMPHI-B", 0, 1),
            (TypeSeance.TD, module, groupe1, "S-204", 1, 2),
            (TypeSeance.TP, module, groupe1, "LABO-3", 3, 3),
            (TypeSeance.CM, modules["GL302"], None, "AMPHI-C", 2, 1),
            (TypeSeance.TD, modules["GL302"], groupe2, "S-205", 4, 2),
        )
        for type_seance, module_seance, groupe, salle_code, jour, creneau_ordre in seances:
            Seance.objects.get_or_create(
                semestre=semestre_edt,
                module=module_seance,
                type=type_seance,
                groupe=groupe,
                enseignant=enseignant,
                salle=salles[salle_code],
                jour=jour,
                creneau=creneaux[creneau_ordre],
                date_ponctuelle=None,
                defaults={"statut": StatutSeance.PUBLIEE, "created_by": comptes["N1"]},
            )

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
            f"  Modules       : {Module.objects.count()} · salles : {Salle.objects.count()}"
        )
        self.stdout.write(
            f"  Groupes       : {groupe1.nom} (GL301) et {groupe2.nom} (GL302)"
        )
        self.stdout.write(
            f"  Emploi du temps : {Seance.objects.filter(semestre=semestre_edt).count()} seances"
        )
        self.stdout.write(f"  Presences     : {AttendanceSession.objects.count()} feuilles")
        self.stdout.write(f"  Ressources    : {Resource.objects.count()} ressources")
        self.stdout.write("  Comptes (mot de passe %s) :" % MOT_DE_PASSE)
        for matricule, prenom, nom, _email, code, _staff in COMPTES:
            self.stdout.write(f"    {code:<2} {matricule:<14} {prenom} {nom}")
