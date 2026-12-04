"""Jeu de donnees de demonstration commun a P1, M1, M2 et M3.

Usage ::

    python manage.py seed_demo

Comptes crees (mot de passe ``demo12345``) :

====  ==================  ====================================================
Code  Matricule           Usage
====  ==================  ====================================================
A1    ETU-2026-014        Etudiante inscrite au Groupe 1 de GL301
A1    ETU-2026-021        Etudiant absent (justificatif en attente)
N1    N1-DEPARTEMENT      Validation des justificatifs, gestion de l'EDT
N2    N2-FACULTE          Consultation faculte
A3    A3-LOGISTIQUE       Support (lecture seule)
A2    ENS-0042            Enseignant de GL301
N3    N3-RECTORAT         Autorite superieure
====  ==================  ====================================================

La commande est idempotente : elle peut etre relancee sans dupliquer les
donnees. Le jeu couvre un module (GL301), un groupe, un emploi du temps, une
feuille de presence avec un justificatif et deux ressources pedagogiques.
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
    ("ETU-2026-021", "Sami", "Bouzid", "sami.bouzid@example.com", "A1", False),
    ("ETU-2026-033", "Nora", "Kaci", "nora.kaci@example.com", "A1", False),
    ("ETU-2026-047", "Yanis", "Amrani", "yanis.amrani@example.com", "A1", False),
)

CRENEAUX = ((1, "08:30", "10:00"), (2, "10:15", "11:45"), (3, "13:30", "15:00"), (4, "15:15", "16:45"))

SALLES = (
    ("AMPHI-B", "Batiment central", 180, "Projecteur"),
    ("S-204", "Batiment B", 35, "Projecteur"),
    ("LABO-3", "Batiment C", 24, "24 postes"),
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
        annee = self._annee_academique()
        faculte, _ = Faculty.objects.get_or_create(
            code="FST", defaults={"name": "Faculte des sciences et technologies"}
        )
        departement, _ = Department.objects.get_or_create(
            faculty=faculte, code="GL", defaults={"name": "Genie logiciel"}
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
        module, _ = Module.objects.get_or_create(
            teaching_unit=ue,
            code=MODULE_CODE,
            defaults={"name": "Architecture logicielle", "credits": 6},
        )
        return annee, programme, module

    # -- Commande -----------------------------------------------------------
    @transaction.atomic
    def handle(self, *args, **options):
        ensure_default_roles()
        comptes = {
            code: self._compte(matricule, prenom, nom, email, code, is_staff)
            for matricule, prenom, nom, email, code, is_staff in COMPTES
        }

        annee, programme, module = self._structure()
        enseignant = comptes["A2"]

        TeachingAssignment.objects.get_or_create(
            teacher=enseignant, module=module, academic_year=annee
        )

        groupes = {}
        for nom in ("Groupe 1", "Groupe 2"):
            groupe, _ = ModuleGroup.objects.get_or_create(module=module, nom=nom)
            groupes[nom] = groupe
        groupe1 = groupes["Groupe 1"]

        etudiants = User.objects.filter(matricule__startswith="ETU-").order_by("matricule")

        for etudiant in etudiants:
            StudentEnrollment.objects.get_or_create(
                student=etudiant,
                program=programme,
                academic_year=annee,
                defaults={"level": 3},
            )
            Enrollment.objects.get_or_create(etudiant=etudiant, groupe=groupe1)

        # -- M1 : emploi du temps -------------------------------------------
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
        for code, batiment, capacite, equipement in SALLES:
            salle, _ = Salle.objects.get_or_create(
                code=code,
                defaults={
                    "batiment": batiment,
                    "capacite": capacite,
                    "equipement": equipement,
                    "statut": StatutSalle.DISPONIBLE,
                },
            )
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
            (TypeSeance.CM, None, "AMPHI-B", 0, 1),
            (TypeSeance.TD, groupe1, "S-204", 1, 2),
            (TypeSeance.TP, groupe1, "LABO-3", 3, 3),
        )
        for type_seance, groupe, salle_code, jour, creneau_ordre in seances:
            Seance.objects.get_or_create(
                semestre=semestre_edt,
                module=module,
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
            for etudiant in etudiants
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
        for etudiant in etudiants:
            absent = etudiant.matricule == "ETU-2026-021"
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
        self.stdout.write(f"  Module        : {module.code} — {module.name}")
        self.stdout.write(f"  Groupe        : {groupe1.nom} ({etudiants.count()} etudiants)")
        self.stdout.write(f"  Emploi du temps : {Seance.objects.filter(semestre=semestre_edt).count()} seances")
        self.stdout.write(f"  Presences     : {AttendanceSession.objects.count()} feuilles")
        self.stdout.write(f"  Ressources    : {Resource.objects.count()} ressources")
        self.stdout.write("  Comptes (mot de passe %s) :" % MOT_DE_PASSE)
        for matricule, prenom, nom, _email, code, _staff in COMPTES:
            self.stdout.write(f"    {code:<2} {matricule:<14} {prenom} {nom}")
