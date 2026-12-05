"""Kit de démonstration officiel — CDC Hackathon R2 Pédagogie (Ver2.0, §7).

Usage ::

    python manage.py seed_demo

Le kit reproduit le jeu de données imposé par le cahier des charges (§7,
« Kit fourni aux équipes au démarrage ») afin que les 11 étapes du scénario
de démonstration (§9) soient réalisables sur les données réelles du backend.

Contenu (identifiants stables, commande idempotente) :

* référentiel : 8 facultés, 2 départements de la même faculté (GL et IA) ;
* structure détaillée : 2 spécialités par département, 2 sections de 3 groupes
  d'environ 30 étudiants par spécialité (le groupe applicatif est
  ``(parcours, niveau)`` ; la section est le niveau, le groupe de TD/TP est
  porté par ``group_label``) ;
* 8 enseignants permanents (dont ``ENS-0042`` qui intervient dans les deux
  départements) et 2 vacataires ;
* 6 matières au département GL (``GL301`` à ``GL306``, dont ``GL304`` non
  comptée pour les absences) et 3 matières au département IA (``IA301`` à
  ``IA303``) pour que le second chef et le doyen disposent de données réelles ;
* 12 salles de types variés dont ``SALLE-MNT`` en maintenance ; l'attribution
  aux départements reste à faire par la faculté (N2) pendant la démo ;
* calendrier universitaire : 2 jours fériés dans les 6 premières semaines, une
  période de vacances, la période du Ramadan et une période d'EMD de 2 semaines ;
* campagne de vœux ouverte (clôture à J+2) avec les besoins du semestre et les
  fiches de 7 enseignants sur 8 (``ENS-0047`` est le retardataire), dont un
  besoin que nul vœu ne couvre (``GL306`` TP) ;
* EDT de départ : semaines passées publiées, semaines à venir en brouillon avec
  volontairement 5 conflits réels (enseignant, salle, groupe, capacité, type de
  salle) détectés par ``schedule.conflict_detection`` ;
* 3 étudiants endettés (dont un dont la dette chevauche une séance de son
  groupe) ;
* historique d'appels de 6 semaines : un étudiant à 4 absences, un à 5, un à 6
  en TD dans ``GL301`` (matière comptée), un à 7 absences dans ``GL304``
  (matière non comptée) et un dont 3 des 6 absences sont en CM ;
* deux dossiers d'exclusion d'exemple, chacun appuyé sur un rapport de
  présence factice de 3 séances / 3 absences : un dossier confirmé par la
  faculté et un dossier en attente de décision ;
* deux EMD publiés sur la période d'examens ;
* une séance « du jour » avec feuille ouverte (appel/QR en direct) et une
  séance du jour sans feuille (absence enseignant présumée à +15 min).

Comptes créés (mot de passe de développement ``demo12345``) :

====================  =========  ==============================================
Matricule             Rôle       Usage
====================  =========  ==============================================
N3-RECTORAT           N3         Calendrier universitaire, vue globale
N2-FACULTE            N2         Attribution des salles, validation EDT, doyen
N1-DEPARTEMENT        N1 (GL)    Chef du département Génie logiciel
N1-IA-DEPARTEMENT     N1 (IA)    Second chef : ne voit que son département
A3-LOGISTIQUE         A3         Support logistique (lecture seule)
ENS-0042              A2         Enseignant des deux départements
ENS-0043 … ENS-0047   A2         Enseignants permanents du département GL
ENS-0050 / ENS-0051   A2         Enseignants permanents du département IA
VAC-0011 / VAC-0012   A2         Vacataires (affectation directe, RG-22)
ETU-2026-014/015/021   A1        4 / 5 / 6 absences en TD (GL301, GL3 G1)
ETU-2026-033          A1         7 absences en GL304 (matière non comptée)
ETU-2026-047          A1         6 absences dont 3 en CM (GL302)
ETU-2026-099          A1         Étudiant endetté (GL3 G2, dette GL301)
====================  =========  ==============================================

Tous les étudiants du kit peuvent se connecter avec ``demo12345`` (comptes de
développement uniquement). La commande est idempotente et ne supprime rien.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from academic_structure.models import (
    AcademicYear,
    DebtEnrollment,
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
    ExclusionStatus,
    JustificationStatus,
    SessionStatus,
)
from attendance.models import (
    AttendanceRecord,
    AttendanceSession,
    ExclusionCase,
    Justification,
    ModuleAbsencePolicy,
)
from attendance.services.alerts import evaluate
from attendance.services.attendance import ATTENDANCE_WINDOW_MINUTES
from attendance.services.counters import recalculate
from authorization.models import UserRole
from authorization.services import assign_role, ensure_default_roles, revoke_role
from charges.models import (
    CampaignStatus,
    TeacherWish,
    TeachingNeed,
    WishCampaign,
    WishChoice,
    WishStatus,
)
from notifications.services import notify_many
from organization.models import ResourceCategory
from schedule.calendar import services as calendar_services
from schedule.constants import (
    RAMADAN_TIME_SLOTS,
    TIME_SLOTS,
    WORKING_WEEKDAYS,
    CalendarKind,
    RoomKind,
    SessionStatus as StatutSeanceEdt,
    SessionType,
)
from schedule.models import (
    AcademicCalendarEntry,
    ExamSession,
    Room,
    ScheduleSession,
    TeacherWorkloadProfile,
)
from uploads.models import Resource
from versioning.services import creer_version

User = get_user_model()

MOT_DE_PASSE = "demo12345"
MODULE_CODE = "GL301"
MODULE_NON_COMPTEE = "GL304"
PDF_DEMO = b"%PDF-1.4\n% Demonstration - ressource pedagogique GL301\n"

# --------------------------------------------------------------------------- calendrier
ANNEE_LABEL = "2026-2027"
ANNEE_DEBUT = date(2026, 9, 6)
ANNEE_FIN = date(2027, 7, 31)
SEMESTRE_DEBUT = date(2026, 9, 6)
SEMESTRE_FIN = date(2027, 3, 31)

# --------------------------------------------------------------------------- referentiel
FACULTE_DEMO = ("FST", "Faculté des sciences et technologies")
AUTRES_FACULTES = (
    ("FSH", "Faculté des sciences humaines"),
    ("FDSP", "Faculté de droit et des sciences politiques"),
    ("FSE", "Faculté des sciences économiques"),
    ("FMM", "Faculté de médecine"),
    ("FST-M", "Faculté des sciences et techniques de Monastir"),
    ("ISG", "Institut supérieur de gestion"),
    ("ENS", "École normale supérieure"),
)

DEPARTEMENT_GL = ("GL", "Génie logiciel")
DEPARTEMENT_IA = ("IA", "Intelligence artificielle")

#: (code, nom, département, libellé du diplôme)
PROGRAMMES = (
    ("GL", "Licence Génie logiciel", "GL", Program.Degree.LICENCE),
    ("SI", "Licence Systèmes d'information", "GL", Program.Degree.LICENCE),
    ("IA", "Licence Intelligence artificielle", "IA", Program.Degree.LICENCE),
    ("DS", "Master Data science", "IA", Program.Degree.MASTER),
)

#: (code, nom, crédits) — 6 matières du département GL, dont GL304 non comptée.
MODULES_GL = (
    ("GL301", "Architecture logicielle", 6),
    ("GL302", "Bases de données avancées", 6),
    ("GL303", "Génie logiciel", 5),
    ("GL304", "Développement personnel", 3),
    ("GL305", "Réseaux", 4),
    ("GL306", "Systèmes d'exploitation", 5),
)
MODULES_IA = (
    ("IA301", "Apprentissage automatique", 6),
    ("IA302", "Traitement du langage naturel", 5),
    ("IA303", "Vision par ordinateur", 5),
)

#: Sections (niveaux) et groupes de TD/TP : 2 sections de 3 groupes.
NIVEAUX = (3, 4)
GROUPES = ("G1", "G2", "G3")
TAILLE_GROUPE = 30

# --------------------------------------------------------------------------- salles
# 12 salles, types variés, une en maintenance, aucune affectée à un département.
SALLES = (
    ("AMPHI-A", "Amphithéâtre A", "Bâtiment central", 240, RoomKind.AMPHI, False),
    ("AMPHI-B", "Amphithéâtre B", "Bâtiment central", 180, RoomKind.AMPHI, False),
    ("AMPHI-C", "Amphithéâtre C", "Bâtiment central", 150, RoomKind.AMPHI, False),
    ("AMPHI-D", "Petit amphithéâtre D", "Bâtiment central", 20, RoomKind.AMPHI, False),
    ("S-101", "Salle 101", "Bâtiment A", 40, RoomKind.SALLE, False),
    ("S-204", "Salle 204", "Bâtiment B", 35, RoomKind.SALLE, False),
    ("S-205", "Salle 205", "Bâtiment B", 35, RoomKind.SALLE, False),
    ("S-310", "Salle 310", "Bâtiment B", 30, RoomKind.SALLE, False),
    ("S-311", "Salle 311", "Bâtiment B", 30, RoomKind.SALLE, False),
    ("LABO-1", "Laboratoire 1", "Bâtiment C", 24, RoomKind.LABO, False),
    ("LABO-3", "Laboratoire 3", "Bâtiment C", 24, RoomKind.LABO, False),
    ("SALLE-MNT", "Salle en travaux", "Bâtiment D", 25, RoomKind.SALLE, True),
)

# --------------------------------------------------------------------------- comptes
#: (matricule, prénom, nom, email, code rôle, is_staff)
COMPTES_STAFF = (
    ("N3-RECTORAT", "Farid", "Benali", "n3@example.com", "N3", True),
    ("N2-FACULTE", "Rachid", "Amrani", "n2@example.com", "N2", False),
    ("N1-DEPARTEMENT", "Amina", "Trabelsi", "zeharabdou82@gmail.com", "N1", True),
    ("N1-IA-DEPARTEMENT", "Slim", "Jlassi", "n1.ia@example.com", "N1", True),
    ("A3-LOGISTIQUE", "Houda", "Mansouri", "a3@example.com", "A3", False),
)

#: (matricule, prénom, nom, email, département)
ENSEIGNANTS = (
    ("ENS-0042", "Amine", "Cherif", "zeharabdou81@gmail.com", "GL"),
    ("ENS-0043", "Sami", "Khelifi", "sami.khelifi@example.com", "GL"),
    ("ENS-0044", "Nadia", "Bouazizi", "nadia.bouazizi@example.com", "GL"),
    ("ENS-0045", "Walid", "Sassi", "walid.sassi@example.com", "GL"),
    ("ENS-0046", "Leila", "Gharbi", "leila.gharbi@example.com", "GL"),
    ("ENS-0047", "Omar", "Ben Youssef", "omar.benyoussef@example.com", "GL"),
    ("ENS-0050", "Hedi", "Mrad", "hedi.mrad@example.com", "IA"),
    ("ENS-0051", "Salma", "Chaabane", "salma.chaabane@example.com", "IA"),
)
VACATAIRES = (
    ("VAC-0011", "Faten", "Zouari", "faten.zouari@example.com", "GL"),
    ("VAC-0012", "Riadh", "Hamdi", "riadh.hamdi@example.com", "IA"),
)

#: Étudiants nommés : (matricule, prénom, nom, programme, niveau, groupe)
ETUDIANTS_NOMMES = (
    ("ETU-2026-014", "Lina", "Haddad", "GL", 3, "G1"),
    ("ETU-2026-015", "Karim", "Bensalem", "GL", 3, "G1"),
    ("ETU-2026-021", "Sami", "Bouzid", "GL", 3, "G1"),
    ("ETU-2026-033", "Nora", "Kaci", "GL", 3, "G1"),
    ("ETU-2026-047", "Yanis", "Amrani", "GL", 3, "G1"),
    ("ETU-2026-099", "Ines", "Ferhat", "GL", 3, "G2"),
)

PRENOMS = (
    "Yasmine", "Mehdi", "Rania", "Bilel", "Aya", "Anis", "Sarra", "Hamza",
    "Mariem", "Nizar", "Chaima", "Ayoub", "Sirine", "Fares", "Amira", "Zied",
    "Hiba", "Wael", "Nesrine", "Malek",
)
NOMS = (
    "Ben Ali", "Trabelsi", "Gharbi", "Mansour", "Saidi", "Bouziane", "Hamdi",
    "Kefi", "Chouchane", "Mbarek", "Louati", "Riahi", "Belhaj", "Souissi",
    "Ayari", "Dridi", "Toumi", "Guesmi", "Jaziri", "Mejri",
)

# --------------------------------------------------------------------------- EDT
#: (module, type, sous-groupe, jour Python, créneau, salle, enseignant)
#: jour : 6 = dimanche, 0 = lundi, 1 = mardi, 2 = mercredi, 3 = jeudi (RG-01).
PLAN_GL = (
    ("GL301", SessionType.CM, "", 6, 1, "AMPHI-A", "ENS-0042"),
    ("GL301", SessionType.TD, "G1", 6, 2, "S-204", "ENS-0043"),
    ("GL301", SessionType.TD, "G2", 6, 2, "S-205", "ENS-0042"),
    ("GL301", SessionType.TD, "G3", 6, 2, "S-310", "ENS-0044"),
    ("GL301", SessionType.TP, "G1", 6, 3, "LABO-1", "ENS-0043"),
    ("GL301", SessionType.TP, "G2", 6, 3, "LABO-3", "ENS-0042"),
    ("GL301", SessionType.TP, "G3", 6, 4, "LABO-1", "ENS-0043"),
    ("GL302", SessionType.CM, "", 0, 1, "AMPHI-A", "ENS-0043"),
    ("GL302", SessionType.TD, "G1", 0, 2, "S-204", "ENS-0044"),
    ("GL302", SessionType.TD, "G2", 0, 2, "S-205", "ENS-0043"),
    ("GL302", SessionType.TD, "G3", 0, 2, "S-310", "ENS-0042"),
    ("GL302", SessionType.TP, "G1", 0, 3, "LABO-1", "ENS-0044"),
    ("GL302", SessionType.TP, "G2", 0, 3, "LABO-3", "ENS-0043"),
    ("GL302", SessionType.TP, "G3", 0, 4, "LABO-1", "ENS-0044"),
    ("GL303", SessionType.CM, "", 1, 1, "AMPHI-A", "ENS-0044"),
    ("GL303", SessionType.TD, "G1", 1, 2, "S-204", "ENS-0045"),
    ("GL303", SessionType.TD, "G2", 1, 2, "S-205", "ENS-0044"),
    ("GL303", SessionType.TD, "G3", 1, 2, "S-310", "ENS-0043"),
    ("GL304", SessionType.CM, "", 2, 1, "AMPHI-A", "ENS-0045"),
    ("GL304", SessionType.TD, "G1", 2, 2, "S-204", "ENS-0046"),
    ("GL304", SessionType.TD, "G1", 3, 4, "S-205", "ENS-0046"),
    # Groupe de rattrapage GL301 (étudiants en dette) : même jour/créneau que
    # GL302 TD G2, pour que la dette de ETU-2026-099 (GL3 G2) chevauche une
    # séance de son groupe (CDC §7 / RG-21 / E-10).
    ("GL301", SessionType.TD, "RATT", 0, 2, "S-311", "ENS-0045"),
)
PLAN_IA = (
    ("IA301", SessionType.CM, "", 3, 1, "AMPHI-B", "ENS-0042"),
    ("IA301", SessionType.TD, "G1", 3, 2, "S-204", "ENS-0050"),
    ("IA302", SessionType.CM, "", 3, 3, "AMPHI-B", "ENS-0050"),
)

#: Conflits volontaires (kit §7) : mêmes date/créneau deux à deux.
#: (étiquette, module, type, sous-groupe, salle, enseignant, jour+1, créneau)
CONFLITS = (
    # 1. Conflit enseignant : ENS-0046 a deux séances au même créneau.
    ("CONFLIT-1", "GL305", SessionType.TD, "G1", "S-311", "ENS-0046", 0, 5),
    ("CONFLIT-1", "GL306", SessionType.TD, "G2", "S-310", "ENS-0046", 0, 5),
    # 2. Conflit salle : deux séances dans S-311 au même créneau.
    ("CONFLIT-2", "GL305", SessionType.TD, "G2", "S-311", "ENS-0044", 0, 6),
    ("CONFLIT-2", "GL306", SessionType.TD, "G3", "S-311", "ENS-0047", 0, 6),
    # 3. Conflit groupe : deux séances du même groupe (GL3 G3) au même créneau.
    ("CONFLIT-3", "GL305", SessionType.TD, "G3", "S-310", "ENS-0045", 1, 5),
    ("CONFLIT-3", "GL306", SessionType.TP, "G3", "LABO-1", "ENS-0047", 1, 5),
    # 4. Conflit salle + capacité : CM de 90 étudiants dans AMPHI-D (20 places).
    ("CONFLIT-4", "GL305", SessionType.CM, "", "AMPHI-D", "ENS-0046", 2, 5),
    ("CONFLIT-4", "GL306", SessionType.TD, "G2", "AMPHI-D", "ENS-0047", 2, 5),
    # 5. Conflit salle + type : TP dans une salle de TD (S-101).
    ("CONFLIT-5", "GL305", SessionType.TP, "G2", "S-101", "ENS-0046", 3, 5),
    ("CONFLIT-5", "GL306", SessionType.TD, "G3", "S-101", "ENS-0047", 3, 5),
)

#: Besoins du semestre (module, type, séances/semaine).
BESOINS = (
    ("GL301", SessionType.CM, 1),
    ("GL301", SessionType.TD, 3),
    ("GL301", SessionType.TP, 3),
    ("GL302", SessionType.CM, 1),
    ("GL302", SessionType.TD, 3),
    ("GL302", SessionType.TP, 3),
    ("GL303", SessionType.CM, 1),
    ("GL303", SessionType.TD, 3),
    ("GL304", SessionType.CM, 1),
    ("GL304", SessionType.TD, 2),
    ("GL305", SessionType.CM, 1),
    ("GL306", SessionType.CM, 1),
    # Aucun vœu ne couvre ce besoin : N1 affecte un vacataire (RG-22).
    ("GL306", SessionType.TP, 1),
)
BESOINS_IA = (
    ("IA301", SessionType.CM, 1),
    ("IA301", SessionType.TD, 1),
    ("IA302", SessionType.CM, 1),
    ("IA303", SessionType.CM, 1),
)

#: Fiches de vœux déposées : (enseignant, [(module, type), ...] classés).
VOEUX = (
    (
        "ENS-0042",
        [("GL301", "CM"), ("GL301", "TD"), ("GL304", "CM"), ("GL306", "TD"),
         ("GL305", "CM"), ("GL302", "TP"), ("GL301", "TP")],
    ),
    ("ENS-0043", [("GL301", "TD"), ("GL302", "CM"), ("GL303", "TD")]),
    ("ENS-0044", [("GL302", "TD"), ("GL303", "CM"), ("GL304", "CM")]),
    ("ENS-0045", [("GL303", "TD"), ("GL304", "CM"), ("GL305", "CM")]),
    ("ENS-0046", [("GL304", "TD"), ("GL305", "TD"), ("GL306", "CM")]),
)
VOEUX_IA = (
    ("ENS-0050", [("IA301", "CM"), ("IA301", "TD"), ("IA302", "CM")]),
    ("ENS-0051", [("IA302", "CM"), ("IA303", "CM"), ("IA303", "TD")]),
)
#: Créneaux déclarés indisponibles (RG-08) : libellés officiels.
INDISPONIBLES = {
    "ENS-0044": ["Jeudi 08:00-09:30", "Jeudi 09:40-11:10"],
    "ENS-0046": ["Dimanche 14:40-16:10"],
}


class Command(BaseCommand):
    help = "Crée le kit de démonstration officiel CDC §7 (idempotent, non destructif)."

    # =====================================================================
    # Aides
    # =====================================================================
    def _arg(self, options):
        return options or {}

    # =====================================================================
    # Ancre de démonstration (I1)
    # =====================================================================
    def add_arguments(self, parser):
        parser.add_argument(
            "--anchor",
            dest="anchor",
            default=None,
            help=(
                "Date/heure de référence de la démonstration (ISO 8601, ex. "
                "« 2026-12-05T12:45 » ou « 2026-12-05 »). Par défaut : maintenant."
            ),
        )

    def _resolve_anchor(self, valeur):
        """Ancre locale consciente du fuseau (défaut : maintenant)."""
        if not valeur:
            return timezone.localtime(timezone.now())
        brut = str(valeur).strip()
        moment = parse_datetime(brut)
        if moment is None:
            try:
                jour = date.fromisoformat(brut)
            except ValueError:
                raise CommandError(
                    "Ancre invalide : utilisez le format ISO 8601 "
                    "(ex. « 2026-12-05T12:45 » ou « 2026-12-05 »)."
                ) from None
            moment = datetime.combine(jour, time(8, 0))
        if timezone.is_naive(moment):
            moment = timezone.make_aware(moment, timezone.get_current_timezone())
        return timezone.localtime(moment)

    def _plan_demo(self, annee):
        """Jour enseignant et créneau démontrable, déduits du calendrier réel.

        * un jour bloqué (week-end, férié, vacances) est reporté au jour
          enseignant suivant, dans le semestre ;
        * le créneau choisi est un créneau réel de la grille (grille Ramadan
          comprise) dont la fenêtre RG-09 n'est pas encore fermée à l'ancre ;
        * jamais le premier créneau de la journée : la séance « absence
          présumée » a besoin d'un créneau précédent le même jour (RG-14).
        """
        ancre = self.ancre
        jour = ancre.date()
        heure = ancre.time()
        fuseau = timezone.get_current_timezone()
        for _tentative in range(60):
            if SEMESTRE_DEBUT <= jour <= SEMESTRE_FIN and not calendar_services.is_blocked(jour, annee.pk):
                grille = calendar_services.slot_grid(jour, annee.pk)
                seuil = timezone.make_aware(datetime.combine(jour, heure), fuseau) - timedelta(
                    minutes=ATTENDANCE_WINDOW_MINUTES
                )
                for index, spec in enumerate(grille):
                    if index == 0:
                        continue
                    debut = timezone.make_aware(
                        datetime.combine(jour, time.fromisoformat(spec["start"])), fuseau
                    )
                    if debut >= seuil:
                        return jour, index
                # L'heure de l'ancre ne permet plus de démonstration ce jour-là
                # (après le dernier créneau) : le jour suivant vise 08:00.
                heure = time(8, 0)
            jour += timedelta(days=1)
        raise CommandError(
            "Aucun jour enseignant démontrable trouvé dans les 60 jours suivant l'ancre."
        )

    def _kit_session(self, semestre, etiquette, valeurs):
        """Crée ou met à jour une séance du kit, sans jamais la dupliquer.

        La clé naturelle est ``(semestre, notes)`` : elle ne dépend ni de
        l'heure d'exécution ni de la minute de l'ancre, contrairement à
        l'ancienne clé ``start_time``.
        """
        existantes = list(
            ScheduleSession.objects.filter(semester=semestre, notes=etiquette).order_by("pk")
        )
        if not existantes:
            return ScheduleSession.objects.create(notes=etiquette, **valeurs)
        seance = existantes[0]
        for doublon in existantes[1:]:
            feuille = AttendanceSession.objects.filter(timetable_session_id=doublon.pk).exists()
            remplacement = ScheduleSession.objects.filter(original_session=doublon).exists()
            if not feuille and not remplacement:
                doublon.delete()
        for champ, valeur in valeurs.items():
            setattr(seance, champ, valeur)
        seance.notes = etiquette
        seance.save()
        return seance

    def _compte(self, matricule, prenom, nom, email, code_role, is_staff=False, **scope):
        """Compte de démonstration avec mot de passe connu (idempotent)."""
        utilisateur = User.objects.filter(matricule=matricule).first()
        if utilisateur is None:
            utilisateur = User(
                matricule=matricule,
                first_name=prenom,
                last_name=nom,
                email=email,
                is_staff=is_staff,
            )
            utilisateur.set_password(MOT_DE_PASSE)
            utilisateur.save()
        else:
            # Ne jamais écraser un compte réel : seuls les comptes du kit sont reconnus.
            if utilisateur.email != email or utilisateur.first_name != prenom:
                raise CommandError(
                    f"Collision sur le compte {matricule} : un compte non-démo existe déjà. "
                    "Le kit n'écrase jamais de données existantes ; utilisez une base dédiée "
                    "(DB_NAME=demo.sqlite3)."
                )
            if not utilisateur.has_usable_password():
                utilisateur.set_password(MOT_DE_PASSE)
                utilisateur.save(update_fields=["password"])
        return utilisateur

    def _role(self, utilisateur, code, **scope):
        """Attribue un rôle porté (ex. N1 limité à son département)."""
        global_grants = UserRole.objects.filter(
            user=utilisateur,
            role__code=code,
            is_active=True,
            faculty__isnull=True,
            department__isnull=True,
            program__isnull=True,
        )
        if scope and global_grants.exists():
            for grant in global_grants:
                revoke_role(
                    grant,
                    reason="Kit de démonstration : portée explicite (N1/N2/A1/A2)",
                )
        assign_role(utilisateur, code, **scope)
        return utilisateur

    #: Etudiants nommes dont l'adresse reelle remplace l'email genere.
    EMAILS_ETUDIANTS = {"ETU-2026-014": "zeharabdou8@gmail.com"}

    def _etudiant(self, matricule, prenom, nom, programme, annee, niveau, role_a1):
        utilisateur = User.objects.filter(matricule=matricule).first()
        if utilisateur is None:
            email = self.EMAILS_ETUDIANTS.get(matricule, f"{matricule.lower()}@etu.example.com")
            utilisateur = User(
                matricule=matricule,
                first_name=prenom,
                last_name=nom,
                email=email,
            )
            # Les étudiants nommés du kit se connectent (démo) ; les autres
            # comptes de masse n'ont pas de mot de passe utilisable.
            if matricule in {item[0] for item in ETUDIANTS_NOMMES}:
                utilisateur.set_password(MOT_DE_PASSE)
            else:
                utilisateur.set_unusable_password()
            utilisateur.save()
        StudentEnrollment.objects.get_or_create(
            student=utilisateur,
            program=programme,
            academic_year=annee,
            defaults={"level": niveau},
        )
        UserRole.objects.get_or_create(
            user=utilisateur,
            role=role_a1,
            faculty=None,
            department=None,
            program=programme,
            defaults={"is_active": True, "reason": "Kit de démonstration"},
        )
        return utilisateur

    # =====================================================================
    # Structure
    # =====================================================================
    def _annee(self):
        annee = AcademicYear.objects.filter(label=ANNEE_LABEL).first()
        if annee is not None:
            return annee
        # On ne retire jamais le drapeau « année en cours » d'une autre année.
        courante = AcademicYear.objects.filter(is_current=True).exists()
        return AcademicYear.objects.create(
            label=ANNEE_LABEL,
            start_date=ANNEE_DEBUT,
            end_date=ANNEE_FIN,
            is_current=not courante,
        )

    def _structure(self, annee):
        faculte, _ = Faculty.objects.get_or_create(
            code=FACULTE_DEMO[0], defaults={"name": FACULTE_DEMO[1]}
        )
        for code, nom in AUTRES_FACULTES:
            Faculty.objects.get_or_create(code=code, defaults={"name": nom})

        departements = {}
        for code, nom in (DEPARTEMENT_GL, DEPARTEMENT_IA):
            departements[code], _ = Department.objects.get_or_create(
                faculty=faculte, code=code, defaults={"name": nom}
            )

        programmes, semestres, modules = {}, {}, {}
        for code, nom, code_dept, diplome in PROGRAMMES:
            programme, _ = Program.objects.get_or_create(
                department=departements[code_dept],
                code=code,
                defaults={"name": nom, "degree": diplome},
            )
            programmes[code] = programme
            semestre, _ = Semester.objects.get_or_create(
                program=programme,
                academic_year=annee,
                number=5,
                defaults={
                    "label": "Semestre 5",
                    "start_date": SEMESTRE_DEBUT,
                    "end_date": SEMESTRE_FIN,
                },
            )
            # Le semestre existant fait foi (aucune donnée n'est déplacée).
            semestres[code] = semestre
            ue, _ = TeachingUnit.objects.get_or_create(
                program=programme,
                code=f"U3-{code}",
                defaults={
                    "name": f"Unité d'enseignement {code}3",
                    "credits": 30,
                    "semester": semestre,
                },
            )
            modules[code] = []
            definitions = MODULES_GL if code == "GL" else MODULES_IA if code == "IA" else ()
            for code_module, nom_module, credits in definitions:
                module, _ = Module.objects.get_or_create(
                    teaching_unit=ue,
                    code=code_module,
                    defaults={"name": nom_module, "credits": credits},
                )
                modules[code].append(module)
        return faculte, departements, programmes, semestres, modules

    def _salles(self, faculte, semestre):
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
                salle.maintenance_start = semestre.start_date or SEMESTRE_DEBUT
                salle.maintenance_reason = "Travaux de mise aux normes"
                salle.save(
                    update_fields=["maintenance_start", "maintenance_reason", "updated_at"]
                )
            salles[code] = salle
        return salles

    def _calendrier(self, annee, acteur):
        entrees = (
            (CalendarKind.HOLIDAY, "Fête de la Révolution", date(2026, 10, 12), date(2026, 10, 12)),
            (CalendarKind.HOLIDAY, "Fête de l'Évacuation", date(2026, 10, 13), date(2026, 10, 13)),
            (CalendarKind.VACATION, "Vacances d'hiver", date(2026, 12, 20), date(2027, 1, 3)),
            (CalendarKind.RAMADAN, "Période du Ramadan", date(2027, 2, 8), date(2027, 3, 9)),
            (CalendarKind.EXAM, "Session d'examens (EMD)", date(2027, 3, 15), date(2027, 3, 27)),
        )
        for genre, libelle, debut, fin in entrees:
            AcademicCalendarEntry.objects.get_or_create(
                academic_year=annee,
                kind=genre,
                label=libelle,
                start_date=debut,
                defaults={
                    "end_date": fin,
                    "blocks_sessions": genre in (CalendarKind.HOLIDAY, CalendarKind.VACATION),
                    "created_by": acteur,
                },
            )

    # =====================================================================
    # Population
    # =====================================================================
    def _populations(self, annee, programmes, role_a1):
        """Étudiants des 2 sections de 3 groupes de chaque spécialité."""
        groupes = {}  # (programme, niveau, groupe) -> [users]
        compteur = 100
        for code, programme in programmes.items():
            for niveau in NIVEAUX:
                for groupe in GROUPES:
                    membres = []
                    # Les étudiants nommés d'abord (identifiants stables du kit).
                    for matricule, prenom, nom, code_prog, niveau_cible, groupe_cible in ETUDIANTS_NOMMES:
                        if code_prog == code and niveau_cible == niveau and groupe_cible == groupe:
                            membres.append(
                                (matricule, prenom, nom)
                            )
                    while len(membres) < TAILLE_GROUPE:
                        index = compteur
                        prenom = PRENOMS[index % len(PRENOMS)]
                        nom = NOMS[(index // len(PRENOMS)) % len(NOMS)]
                        membres.append((f"ETU-2026-{index:04d}", prenom, nom))
                        compteur += 1
                    utilisateurs = [
                        self._etudiant(matricule, prenom, nom, programme, annee, niveau, role_a1)
                        for matricule, prenom, nom in membres
                    ]
                    groupes[(code, niveau, groupe)] = utilisateurs
        return groupes

    def _enseignants(self, faculte, annee, departements, modules):
        comptes = {}
        for matricule, prenom, nom, email, code_dept in (*ENSEIGNANTS, *VACATAIRES):
            utilisateur = self._compte(matricule, prenom, nom, email, "", False)
            # A2 à l'échelle de la faculté : ENS-0042 intervient dans les 2 départements.
            self._role(utilisateur, "A2", faculty=faculte)
            comptes[matricule] = utilisateur
        # Kit §7 : aucune charge de référence ni pondération n'est pré-saisie
        # pour les permanents (le chef les fixe pendant la démo) ; seuls les
        # vacataires portent un profil (affectation directe RG-22).
        for matricule, _prenom, _nom, _email, _dept in VACATAIRES:
            TeacherWorkloadProfile.objects.get_or_create(
                teacher=comptes[matricule],
                defaults={"grade": "VACATAIRE", "weekly_reference": 6, "is_vacataire": True},
            )

        # Affectations d'enseignement réelles (alimentent M1 et les vœux).
        par_code = {
            module.code: module
            for liste in modules.values()
            for module in liste
        }
        affectations = {
            "GL301": ("ENS-0042", "ENS-0043"),
            "GL302": ("ENS-0043", "ENS-0044"),
            "GL303": ("ENS-0044", "ENS-0045"),
            "GL304": ("ENS-0045", "ENS-0046"),
            "GL305": ("ENS-0046", "ENS-0047"),
            "GL306": ("ENS-0047", "ENS-0046"),
            "IA301": ("ENS-0042", "ENS-0050"),
            "IA302": ("ENS-0050", "ENS-0051"),
            "IA303": ("ENS-0051", "ENS-0050"),
        }
        for code_module, enseignants in affectations.items():
            module = par_code.get(code_module)
            if module is None:
                continue
            for matricule in enseignants:
                TeachingAssignment.objects.get_or_create(
                    teacher=comptes[matricule], module=module, academic_year=annee
                )
        return comptes

    # =====================================================================
    # Campagne de vœux (M0)
    # =====================================================================
    def _campagnes(self, annee, departements, modules, comptes):
        maintenant = timezone.now()
        par_code = {
            module.code: module for liste in modules.values() for module in liste
        }
        campagnes = {}
        for code_dept, besoins, voeux, indisponibles in (
            ("GL", BESOINS, VOEUX, INDISPONIBLES),
            ("IA", BESOINS_IA, VOEUX_IA, {}),
        ):
            departement = departements[code_dept]
            campagne = WishCampaign.objects.filter(
                department=departement, academic_year=annee
            ).first()
            if campagne is None:
                campagne = WishCampaign.objects.create(
                    academic_year=annee,
                    department=departement,
                    title=f"Vœux du semestre 5 — {departement.name}",
                    opens_at=maintenant - timedelta(days=12),
                    closes_at=maintenant + timedelta(days=2),
                    status=CampaignStatus.OPEN,
                    created_by=comptes["N1-DEPARTEMENT"] if code_dept == "GL" else comptes["N1-IA-DEPARTEMENT"],
                )
                destinataires = [
                    utilisateur
                    for matricule, utilisateur in comptes.items()
                    if matricule.startswith("ENS-")
                ]
                notify_many(
                    destinataires,
                    title="Campagne de vœux ouverte",
                    message=(
                        f"La campagne « {campagne.title} » est ouverte. "
                        "Déposez au moins 3 vœux classés avant la clôture."
                    ),
                    category="academique",
                    target_type="wish_campaign",
                    target_id=str(campagne.pk),
                    dedup_key=f"wish-campaign-opened-{campagne.pk}",
                )
            campagnes[code_dept] = campagne

            for code_module, type_seance, seances in besoins:
                module = par_code.get(code_module)
                if module is None:
                    continue
                TeachingNeed.objects.get_or_create(
                    campaign=campagne,
                    module=module,
                    session_type=type_seance,
                    defaults={"weekly_sessions": seances},
                )

            for matricule, choix in voeux:
                fiche, _ = TeacherWish.objects.get_or_create(
                    campaign=campagne, teacher=comptes[matricule]
                )
                if fiche.status != WishStatus.SUBMITTED:
                    fiche.preferred_slots = ["Dimanche 08:00-09:30", "Lundi 08:00-09:30"]
                    fiche.unavailable_slots = indisponibles.get(matricule, [])
                    fiche.status = WishStatus.SUBMITTED
                    fiche.submitted_at = maintenant - timedelta(days=5)
                    fiche.save()
                for rang, (code_module, type_seance) in enumerate(choix, start=1):
                    module = par_code.get(code_module)
                    if module is None:
                        continue
                    WishChoice.objects.get_or_create(
                        wish=fiche,
                        module=module,
                        session_type=type_seance,
                        defaults={"rank": rang, "weekly_sessions": 1},
                    )

        # Politique d'absence : GL304 non comptée, seuil par défaut 5 (RG-11/12).
        module_non_comptee = par_code.get(MODULE_NON_COMPTEE)
        if module_non_comptee is not None:
            ModuleAbsencePolicy.objects.get_or_create(
                module=module_non_comptee,
                defaults={
                    "counts_toward_threshold": False,
                    "cm_counted": False,
                    "threshold": 5,
                    "updated_by": comptes["N1-DEPARTEMENT"],
                },
            )
        return campagnes

    # =====================================================================
    # Emploi du temps (M1)
    # =====================================================================
    def _creneaux(self, jour, annee):
        """Grille normale ou Ramadan selon le calendrier (RG-02 / RG-20)."""
        ramadan = AcademicCalendarEntry.objects.filter(
            academic_year=annee, kind=CalendarKind.RAMADAN, start_date__lte=jour, end_date__gte=jour
        ).exists()
        return RAMADAN_TIME_SLOTS if ramadan else TIME_SLOTS

    def _jours_bloques(self, annee):
        return set(
            AcademicCalendarEntry.objects.filter(
                academic_year=annee, blocks_sessions=True
            ).values_list("start_date", "end_date")
        )

    def _est_bloque(self, jour, periodes):
        return any(debut <= jour <= fin for debut, fin in periodes)

    def _prochains_jours_ouvres(self, depart, nombre, periodes):
        jours, courant = [], depart
        while len(jours) < nombre:
            if courant.weekday() in WORKING_WEEKDAYS and not self._est_bloque(courant, periodes):
                jours.append(courant)
            courant += timedelta(days=1)
        return jours

    def _existe_kit(self, semestre):
        return ScheduleSession.objects.filter(
            semester=semestre, notes__startswith="KIT:"
        ).exists()

    def _edt(self, annee, semestres, modules, salles, comptes, jour_demo):
        semestre = semestres["GL"]
        if self._existe_kit(semestre):
            return  # idempotent : l'EDT du kit est déjà en place
        heritage = ScheduleSession.objects.filter(semester=semestre).exists()
        if heritage:
            raise CommandError(
                "Des séances existent déjà pour ce semestre sans marqueur du kit "
                f"(parcours {semestre.program.code}). Le kit refuse de se mélanger à un "
                "emploi du temps existant. Utilisez une base dédiée :\n"
                "  DB_NAME=demo.sqlite3 python manage.py migrate\n"
                "  DB_NAME=demo.sqlite3 python manage.py seed_demo"
            )

        par_code = {module.code: module for liste in modules.values() for module in liste}
        periodes = self._jours_bloques(annee)
        aujourd_hui = jour_demo
        auteur = comptes["N1-DEPARTEMENT"]
        a_creer = []

        def ajouter(module_code, type_seance, groupe, jour, creneau, code_salle, matricule, tag):
            module = par_code.get(module_code)
            if module is None:
                return
            grille = self._creneaux(jour, annee)
            debut, fin = grille[creneau - 1]
            a_creer.append(
                ScheduleSession(
                    module=module,
                    program=module.teaching_unit.program,
                    semester=semestre,
                    academic_year=annee,
                    level=(semestre.number + 1) // 2,
                    group_label=groupe,
                    teacher=comptes[matricule],
                    room=salles[code_salle],
                    session_type=type_seance,
                    date=jour,
                    start_time=debut,
                    end_time=fin,
                    status=(
                        StatutSeanceEdt.PUBLISHED
                        if jour < aujourd_hui
                        else StatutSeanceEdt.DRAFT
                    ),
                    published_at=(
                        timezone.now() - timedelta(days=1) if jour < aujourd_hui else None
                    ),
                    notes=f"KIT:{tag}",
                    created_by=auteur,
                    updated_by=auteur,
                )
            )

        # Semaine type, hors vacances/fériés et hors jour de démonstration.
        jour = SEMESTRE_DEBUT
        plan = [("GL", *item) for item in PLAN_GL] + [("IA", *item) for item in PLAN_IA]
        while jour <= SEMESTRE_FIN:
            if (
                jour.weekday() in WORKING_WEEKDAYS
                and jour != aujourd_hui
                and not self._est_bloque(jour, periodes)
            ):
                for _famille, module, type_seance, groupe, weekday, creneau, salle, enseignant in plan:
                    if jour.weekday() != weekday:
                        continue
                    ajouter(module, type_seance, groupe, jour, creneau, salle, enseignant, "SERIE")
            jour += timedelta(days=1)

        # 5 conflits réels, sur les prochains jours ouvrés (créneaux 5 et 6).
        jours_conflits = self._prochains_jours_ouvres(
            aujourd_hui + timedelta(days=1), 4, periodes
        )
        for etiquette, module, type_seance, groupe, salle, enseignant, index, creneau in CONFLITS:
            if index > len(jours_conflits) - 1:
                index = len(jours_conflits) - 1
            ajouter(
                module,
                type_seance,
                groupe,
                jours_conflits[index],
                creneau,
                salle,
                enseignant,
                etiquette,
            )

        ScheduleSession.objects.bulk_create(a_creer, batch_size=500)
        return

    def _seances_du_jour(self, annee, semestres, modules, salles, comptes, jour, index_creneau):
        """Séance d'appel en direct + séance sans feuille (RG-14).

        Les deux séances tombent sur un **créneau réel** de la grille du jour
        (grille Ramadan comprise) et sur un **jour enseignant** : aucune ne
        chevauche la pause, et l'ancrage ne dépend plus de la minute du seed.
        Elles sont créées **non ouvertes** : c'est l'enseignant qui ouvre
        l'appel au créneau prévu (RG-09), donc la fenêtre de scan n'expire
        jamais avant la démonstration.
        """
        semestre = semestres["GL"]
        module = modules["GL"][0]
        grille = calendar_services.slot_grid(jour, annee.pk)
        direct = grille[index_creneau]
        precedent = grille[index_creneau - 1]
        maintenant = timezone.now()

        def bornes(spec):
            return time.fromisoformat(spec["start"]), time.fromisoformat(spec["end"])

        debut, fin = bornes(direct)
        directe = self._kit_session(
            semestre,
            "KIT:LIVE",
            {
                "module": module,
                "program": module.teaching_unit.program,
                "semester": semestre,
                "academic_year": annee,
                "level": 3,
                "group_label": "G1",
                "session_type": SessionType.TD,
                "date": jour,
                "start_time": debut,
                "end_time": fin,
                "teacher": comptes["ENS-0043"],
                "room": salles["S-204"],
                "status": StatutSeanceEdt.PUBLISHED,
                "published_at": maintenant,
                "created_by": comptes["N1-DEPARTEMENT"],
                "updated_by": comptes["N1-DEPARTEMENT"],
            },
        )

        # Créneau précédent, même jour : à l'heure de la démo la séance est
        # largement au-delà de +15 min => absence présumée (RG-14).
        debut_precedent, fin_precedent = bornes(precedent)
        module_absence = Module.objects.filter(code="GL302").first() or module
        self._kit_session(
            semestre,
            "KIT:ABSENCE",
            {
                "module": module_absence,
                "program": module_absence.teaching_unit.program,
                "semester": semestre,
                "academic_year": annee,
                "level": 3,
                "group_label": "G2",
                "session_type": SessionType.TD,
                "date": jour,
                "start_time": debut_precedent,
                "end_time": fin_precedent,
                "teacher": comptes["ENS-0044"],
                "room": salles["S-205"],
                "status": StatutSeanceEdt.PUBLISHED,
                "published_at": maintenant,
                "created_by": comptes["N1-DEPARTEMENT"],
                "updated_by": comptes["N1-DEPARTEMENT"],
            },
        )
        return directe

    # =====================================================================
    # Dettes (RG-21)
    # =====================================================================
    def _dettes(self, annee, programmes, modules, etudiants, comptes):
        par_code = {module.code: module for liste in modules.values() for module in liste}
        #: (matricule, module, groupe de la dette, groupe d'origine reel de
        #: l'etudiant — tire de ETUDIANTS_NOMMES, "" = toute la promotion).
        #: ETU-2026-099 (GL3 **G2**, cf. ETUDIANTS_NOMMES) suit le groupe de
        #: rattrapage GL301/RATT (cf. PLAN_GL), cale sur le meme jour/creneau
        #: que GL302 TD **G2** (son propre groupe) : c'est l'etudiant endette
        #: du CDC §7 dont la dette chevauche une seance de son groupe,
        #: demontrable via RG-21 / E-10 — avec le bon groupe d'origine, pas un
        #: groupe par defaut.
        dettes = (
            ("ETU-2026-099", "GL301", "RATT", "G2"),
            ("ETU-2026-033", "GL302", "", "G1"),
            ("ETU-2026-047", "GL303", "", "G1"),
        )
        for matricule, code_module, groupe, groupe_origine in dettes:
            etudiant = etudiants.get(matricule)
            module = par_code.get(code_module)
            if etudiant is None or module is None:
                continue
            DebtEnrollment.objects.get_or_create(
                student=etudiant,
                module=module,
                academic_year=annee,
                defaults={
                    "original_program": programmes["GL"],
                    "original_level": 3,
                    "original_group_label": groupe_origine,
                    "group_label": groupe,
                    "notes": "Dette du semestre précédent (kit de démonstration)",
                    "created_by": comptes["N1-DEPARTEMENT"],
                },
            )

    # =====================================================================
    # Présences (M2)
    # =====================================================================
    def _feuille(self, seance, roster, statut, method=AttendanceMethod.MANUAL):
        # Une feuille déjà liée à cette séance suit son déplacement (ancre
        # changée) au lieu d'en créer une seconde : le kit reste idempotent.
        liee = AttendanceSession.objects.filter(timetable_session_id=seance.pk).first()
        if liee is not None:
            correctifs = {}
            if liee.session_date != seance.date:
                correctifs["session_date"] = seance.date
            if liee.slot != seance.slot:
                correctifs["slot"] = seance.slot
            if correctifs:
                for champ, valeur in correctifs.items():
                    setattr(liee, champ, valeur)
                liee.save(update_fields=[*correctifs, "updated_at"])
            return liee
        feuille, cree = AttendanceSession.objects.get_or_create(
            module=seance.module,
            program=seance.program,
            level=seance.level,
            academic_year=seance.academic_year,
            session_date=seance.date,
            slot=seance.slot,
            defaults={
                "timetable_session_id": seance.pk,
                "session_type": seance.session_type,
                "teacher": seance.teacher,
                "method": method,
                "status": statut,
                "roster": [
                    {"id": u.pk, "matricule": u.matricule, "name": u.get_full_name() or u.matricule}
                    for u in roster
                ],
                "closed_at": timezone.now() if statut == SessionStatus.CLOSED else None,
            },
        )
        return feuille

    def _enregistrements(self, feuille, roster, absents):
        existants = set(
            AttendanceRecord.objects.filter(attendance_session=feuille).values_list(
                "student_id", flat=True
            )
        )
        a_creer = []
        for etudiant in roster:
            if etudiant.pk in existants:
                continue
            absent = etudiant.matricule in absents
            a_creer.append(
                AttendanceRecord(
                    attendance_session=feuille,
                    student=etudiant,
                    matricule=etudiant.matricule,
                    student_name=etudiant.get_full_name() or etudiant.matricule,
                    status=AttendanceStatus.ABSENT if absent else AttendanceStatus.PRESENT,
                    method=AttendanceMethod.MANUAL,
                    absence_state=(
                        AbsenceState.PENDING if absent else AbsenceState.NONE
                    ),
                    marked_by=feuille.teacher,
                    marked_at=timezone.now(),
                )
            )
        if a_creer:
            AttendanceRecord.objects.bulk_create(a_creer, batch_size=500)

    def _presences(self, annee, semestres, modules, groupes, comptes, jour_demo):
        semestre = semestres["GL"]
        aujourd_hui = jour_demo
        cohorte = [
            etudiant
            for groupe in GROUPES
            for etudiant in groupes[("GL", 3, groupe)]
        ]
        g1 = groupes[("GL", 3, "G1")]
        par_code = {module.code: module for liste in modules.values() for module in liste}

        def dernieres(code_module, groupe_label, nombre, type_seance=None):
            requete = ScheduleSession.objects.filter(
                semester=semestre,
                module=par_code[code_module],
                group_label=groupe_label,
                date__lt=aujourd_hui,
                status=StatutSeanceEdt.PUBLISHED,
                notes__startswith="KIT:",
            )
            if type_seance:
                requete = requete.filter(session_type=type_seance)
            return list(requete.order_by("-date")[:nombre])

        # GL301 TD G1 : 4, 5 et 6 absences (matière comptée).
        seances = dernieres("GL301", "G1", 6)
        for index, seance in enumerate(seances):
            feuille = self._feuille(seance, g1, SessionStatus.CLOSED)
            absents = set()
            if index < 4:
                absents.add("ETU-2026-014")
            if index < 5:
                absents.add("ETU-2026-015")
            if index < 6:
                absents.add("ETU-2026-021")
            self._enregistrements(feuille, g1, absents=absents)

        # GL304 TD G1 (matière non comptée) : 7 absences.
        for seance in dernieres("GL304", "G1", 7):
            feuille = self._feuille(seance, g1, SessionStatus.CLOSED)
            self._enregistrements(feuille, g1, absents={"ETU-2026-033"})

        # GL302 : 6 absences dont 3 en CM (CM non comptés par défaut).
        for type_seance, nombre_absent in ((SessionType.CM, 3), (SessionType.TD, 3)):
            groupe = "" if type_seance == SessionType.CM else "G1"
            roster = cohorte if type_seance == SessionType.CM else g1
            for index, seance in enumerate(dernieres("GL302", groupe, 6, type_seance)):
                feuille = self._feuille(seance, roster, SessionStatus.CLOSED)
                self._enregistrements(
                    feuille, roster, absents={"ETU-2026-047"} if index < nombre_absent else set()
                )

        # Compteurs et alertes recalculés depuis les enregistrements (P-04/P-06).
        paires = set()
        for feuille in AttendanceSession.objects.filter(
            module__in=[par_code[code] for code in ("GL301", "GL302", "GL304")],
            academic_year=annee,
            status=SessionStatus.CLOSED,
        ).values_list("module_id", "records__student_id"):
            if feuille[1]:
                paires.add(feuille)
        for module_id, student_id in sorted(paires):
            evaluate(recalculate(student_id, module_id))

        # Justificatif en attente de décision N1 (file du chef de département).
        feuille = (
            AttendanceSession.objects.filter(
                module=par_code["GL301"],
                academic_year=annee,
                status=SessionStatus.CLOSED,
                records__student__matricule="ETU-2026-021",
            )
            .order_by("session_date")
            .first()
        )
        if feuille is not None:
            record = AttendanceRecord.objects.filter(
                attendance_session=feuille, student__matricule="ETU-2026-021"
            ).first()
            if record is not None:
                Justification.objects.get_or_create(
                    record=record,
                    defaults={
                        "student": record.student,
                        "reason": "Certificat médical — grippe",
                        "status": JustificationStatus.PENDING,
                        "deadline_at": timezone.now() + timedelta(days=7),
                    },
                )

        # La séance en direct n'a **pas** de feuille pré-ouverte : c'est
        # l'enseignant qui ouvre l'appel (RG-09) au début du créneau prévu.
        # La fenêtre de scan [début, +15 min] reste donc intacte et valide
        # au moment de la démonstration, sans élargissement du délai.

    # =====================================================================
    # Exclusions d'examen (exemples de démonstration)
    # =====================================================================
    def _exclusions(self, annee, semestres, modules, groupes, comptes, jour_demo):
        """Deux dossiers d'exemple : un confirmé (exclu) et un en attente.

        Chacun s'appuie sur un rapport de présence factice de 3 séances dont
        3 absences (3/3), enregistré dans de vraies feuilles closes pour que
        l'historique et le PDF officiel affichent le détail des 3 absences.
        """
        programme = semestres["GL"].program
        g1 = groupes[("GL", 3, "G1")]
        deja_nommes = {item[0] for item in ETUDIANTS_NOMMES}
        # Deux étudiants anonymes du kit, pour ne pas perturber les compteurs
        # des étudiants nommés (4, 5, 6, 7 absences déjà scénarisées).
        candidats = [etudiant for etudiant in g1 if etudiant.matricule not in deja_nommes]
        if len(candidats) < 2:
            return
        par_code = {module.code: module for liste in modules.values() for module in liste}
        roster = [
            {"id": u.pk, "matricule": u.matricule, "name": u.get_full_name() or u.matricule}
            for u in g1
        ]
        definitions = (
            (
                "EXC-DEMO-0001",
                candidats[0],
                "GL303",
                ExclusionStatus.CONFIRMED,
                "Seuil réglementaire atteint : 3 absences non justifiées sur 3 séances de TD (RG-12).",
                "Exclusion confirmée par la faculté après revue du rapport de présence.",
            ),
            (
                "EXC-DEMO-0002",
                candidats[1],
                "GL305",
                ExclusionStatus.PROPOSED,
                "Dossier transmis au doyen : 3 absences non justifiées sur 3 séances de TD (RG-12).",
                "",
            ),
        )
        for reference, etudiant, code_module, statut, motif, decision in definitions:
            module = par_code.get(code_module)
            if module is None:
                continue
            # Rapport factice : trois feuilles closes, l'étudiant absent aux trois.
            for decalage in (28, 21, 14):
                feuille, _cree = AttendanceSession.objects.get_or_create(
                    module=module,
                    program=programme,
                    level=3,
                    academic_year=annee,
                    session_date=jour_demo - timedelta(days=decalage),
                    slot="08:00-09:30",
                    defaults={
                        "session_type": "TD",
                        "teacher": comptes["ENS-0042"],
                        "method": AttendanceMethod.MANUAL,
                        "status": SessionStatus.CLOSED,
                        "roster": roster,
                        "closed_at": timezone.now(),
                    },
                )
                self._enregistrements(feuille, g1, absents={etudiant.matricule})
            compteur = recalculate(etudiant.pk, module.pk)
            defaults = {
                "student": etudiant,
                "module": module,
                "group_label": "G1",
                "reason": motif,
                "proposed_by": comptes["N1-DEPARTEMENT"],
                "proposed_at": timezone.now() - timedelta(days=3),
                "total_sessions": compteur.total_sessions,
                "absent_count": compteur.absent_count,
                "justified_count": compteur.justified_count,
                "unjustified_count": compteur.unjustified_count,
                "attendance_rate": compteur.attendance_rate,
            }
            if statut == ExclusionStatus.CONFIRMED:
                defaults.update(
                    status=statut,
                    decided_by=comptes["N2-FACULTE"],
                    decided_at=timezone.now() - timedelta(days=1),
                    decision_reason=decision,
                    verification_token="demo-exclusion-confirmee",
                )
            else:
                defaults["status"] = statut
                defaults["verification_token"] = "demo-exclusion-en-attente"
            ExclusionCase.objects.get_or_create(reference=reference, defaults=defaults)

    # =====================================================================
    # EMD
    # =====================================================================
    def _emd(self, annee, semestres, modules, salles, comptes):
        par_code = {module.code: module for liste in modules.values() for module in liste}
        semestre = semestres["GL"]
        programme = semestre.program
        definitions = (
            ("GL301", date(2027, 3, 16), time(8, 0), time(10, 0), "AMPHI-A"),
            ("GL302", date(2027, 3, 18), time(8, 0), time(10, 0), "AMPHI-B"),
        )
        for code_module, jour, debut, fin, salle in definitions:
            module = par_code.get(code_module)
            if module is None:
                continue
            ExamSession.objects.get_or_create(
                module=module,
                program=programme,
                level=3,
                academic_year=annee,
                date=jour,
                start_time=debut,
                defaults={
                    "end_time": fin,
                    "room": salles[salle],
                    "status": StatutSeanceEdt.PUBLISHED,
                    "published_at": timezone.now(),
                    "notes": "KIT:EMD",
                    "created_by": comptes["N1-DEPARTEMENT"],
                },
            )

    # =====================================================================
    # Ressources (B-02)
    # =====================================================================
    def _ressources(self, modules, comptes):
        module = modules["GL"][0]
        enseignant = comptes["ENS-0042"]
        cours = ResourceCategory.objects.get(code=ResourceCategory.Code.COURS)
        td = ResourceCategory.objects.get(code=ResourceCategory.Code.TD)
        annales = ResourceCategory.objects.get(code=ResourceCategory.Code.ANNALES)
        ressources = (
            ("Chapitre 1 — Architecture en couches", cours, True,
             "Support de cours introductif.", None, "Version initiale"),
            ("Corrigé TD 1 (programmé)", td, False,
             "Correction détaillée des exercices, publication différée.",
             timezone.now() + timedelta(days=3), "Version initiale programmée"),
            ("Annales 2026 — examen final", annales, False,
             "Sujet de l'examen de l'an dernier.", None, "Version initiale"),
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
                    ContentFile(PDF_DEMO, name=f"{resource.pk}-demo.pdf"),
                    enseignant,
                    note_version=note,
                )

    # =====================================================================
    # Commande
    # =====================================================================
    @transaction.atomic
    def handle(self, *args, **options):
        ensure_default_roles()
        self.ancre = self._resolve_anchor(options.get("anchor"))

        annee = self._annee()
        from authorization.models import Role

        role_a1 = Role.objects.get(code="A1")

        faculte, departements, programmes, semestres, modules = self._structure(annee)
        comptes = {}
        for matricule, prenom, nom, email, code, staff in COMPTES_STAFF:
            comptes[matricule] = self._compte(matricule, prenom, nom, email, "", staff)
        self._role(comptes["N3-RECTORAT"], "N3")
        self._role(comptes["N2-FACULTE"], "N2", faculty=faculte)
        self._role(comptes["N1-DEPARTEMENT"], "N1", department=departements["GL"])
        self._role(comptes["N1-IA-DEPARTEMENT"], "N1", department=departements["IA"])
        self._role(comptes["A3-LOGISTIQUE"], "A3")

        comptes_enseignants = self._enseignants(faculte, annee, departements, modules)
        comptes.update(comptes_enseignants)

        groupes = self._populations(annee, programmes, role_a1)
        etudiants = {
            etudiant.matricule: etudiant
            for membres in groupes.values()
            for etudiant in membres
        }

        salles = self._salles(faculte, semestres["GL"])
        self._calendrier(annee, comptes["N3-RECTORAT"])
        # Le calendrier doit exister avant de résoudre le jour de démonstration.
        jour_demo, creneau_demo = self._plan_demo(annee)
        self.stdout.write(
            f"  Ancre {self.ancre:%d/%m/%Y %H:%M} → séance en direct le "
            f"{jour_demo:%d/%m/%Y} "
            f"({calendar_services.slot_grid(jour_demo, annee.pk)[creneau_demo]['label']})."
        )
        self._campagnes(annee, departements, modules, comptes)

        # Dettes avant l'EDT pour que le contrôle RG-21 voie les inscriptions.
        self._dettes(annee, programmes, modules, etudiants, comptes)
        self._edt(annee, semestres, modules, salles, comptes, jour_demo)
        self._seances_du_jour(annee, semestres, modules, salles, comptes, jour_demo, creneau_demo)
        self._presences(annee, semestres, modules, groupes, comptes, jour_demo)
        self._exclusions(annee, semestres, modules, groupes, comptes, jour_demo)
        self._emd(annee, semestres, modules, salles, comptes)
        self._ressources(modules, comptes)

        # -- Groupes d'accès aux ressources (GL301) -------------------------
        module = modules["GL"][0]
        for nom_groupe, label, membres in (
            ("Groupe 1", "G1", groupes[("GL", 3, "G1")]),
            ("Groupe 2", "G2", groupes[("GL", 3, "G2")]),
            ("Groupe 3", "G3", groupes[("GL", 3, "G3")]),
        ):
            groupe, _ = ModuleGroup.objects.get_or_create(module=module, nom=nom_groupe)
            for etudiant in membres:
                Enrollment.objects.get_or_create(etudiant=etudiant, groupe=groupe)

        # -- Journal de préparation ----------------------------------------
        seances_kit = ScheduleSession.objects.filter(
            semester=semestres["GL"], notes__startswith="KIT:"
        )
        self.stdout.write(self.style.SUCCESS("Kit de démonstration CDC §7 prêt."))
        self.stdout.write(
            f"  Facultés {Faculty.objects.count()} · départements {Department.objects.count()} "
            f"· parcours {Program.objects.count()} · modules {Module.objects.count()}"
        )
        self.stdout.write(
            f"  Étudiants {StudentEnrollment.objects.filter(academic_year=annee).count()} "
            f"· enseignants {len(ENSEIGNANTS)} permanents + {len(VACATAIRES)} vacataires"
        )
        self.stdout.write(
            f"  Salles {Room.objects.count()} · EMD {ExamSession.objects.filter(academic_year=annee).count()} "
            f"· campagnes {WishCampaign.objects.filter(academic_year=annee).count()}"
        )
        self.stdout.write(
            f"  EDT : {seances_kit.count()} séances "
            f"({seances_kit.filter(status=StatutSeanceEdt.PUBLISHED).count()} publiées, "
            f"{seances_kit.filter(status=StatutSeanceEdt.DRAFT).count()} en brouillon, "
            "dont 5 conflits volontaires)"
        )
        self.stdout.write(
            f"  Feuilles de présence : "
            f"{AttendanceSession.objects.filter(academic_year=annee).count()}"
        )
        self.stdout.write(
            f"  Dossiers d'exclusion : {ExclusionCase.objects.count()} "
            f"(dont {ExclusionCase.objects.filter(status=ExclusionStatus.PROPOSED).count()} "
            "en attente)"
        )
        self.stdout.write("  Comptes de développement (mot de passe %s) :" % MOT_DE_PASSE)
        for matricule, prenom, nom, _email, code, _staff in COMPTES_STAFF:
            self.stdout.write(f"    {code:<2} {matricule:<20} {prenom} {nom}")
        self.stdout.write("    A2 ENS-0042 … ENS-0051, VAC-0011/0012")
        self.stdout.write("    A1 ETU-2026-014/015/021/033/047/099")
