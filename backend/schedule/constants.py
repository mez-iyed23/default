"""Constantes du module emploi du temps (M1)."""
from __future__ import annotations

from django.db import models


class SessionType(models.TextChoices):
    CM = "CM", "Cours magistral"
    TD = "TD", "Travaux diriges"
    TP = "TP", "Travaux pratiques"
    #: Session d'examen (EMD) : affichee dans l'emploi du temps de l'etudiant.
    EMD = "EMD", "Examen (EMD)"


class SessionStatus(models.TextChoices):
    DRAFT = "DRAFT", "Brouillon"
    PUBLISHED = "PUBLISHED", "Publiee"
    CANCELLED = "CANCELLED", "Annulee"
    # Rattrapage demande par l'enseignant, en attente de decision.
    REQUESTED = "REQUESTED", "Rattrapage demande"
    REJECTED = "REJECTED", "Rattrapage refuse"


class RoomKind(models.TextChoices):
    AMPHI = "AMPHI", "Amphitheatre"
    SALLE = "SALLE", "Salle de TD"
    LABO = "LABO", "Laboratoire / salle TP"
    AUTRE = "AUTRE", "Autre"


class PublicationStatus(models.TextChoices):
    PENDING = "PENDING", "En attente de validation"
    PUBLISHED = "PUBLISHED", "Publie"
    REJECTED = "REJECTED", "Rejete"
    CANCELLED = "CANCELLED", "Annule"


#: Seances qui occupent reellement un creneau (enseignant, salle, groupe).
BLOCKING_STATUSES = (SessionStatus.DRAFT, SessionStatus.PUBLISHED)

#: Seances qui ne sont plus modifiables librement (emploi du temps verrouille).
LOCKED_STATUSES = (SessionStatus.PUBLISHED,)

#: Roles P1.
STUDENT = "A1"
TEACHER = "A2"
#: CDC §3 : personnel ATS, acces lecture seule a l'emploi du temps (support
#: logistique), sans perimetre restreint (role attribue sans portee).
SUPPORT = "A3"
ADMIN_ROLES = ("N1", "N2", "N3")
#: Ecriture sur les cours et l'emploi du temps : le departement (N1) cree et
#: gere les cours ; N3 (scolarite/rectorat) conserve la supervision globale.
#: N2 (doyen) est strictement en lecture seule sur ces donnees.
COURSE_WRITE_ROLES = ("N1", "N3")
#: Corrections d'un emploi du temps publie : N1 dans son departement
#: (CDC §3 « le chef de departement construit et publie l'EDT »), N3 en
#: supervision. N2 (doyen) reste en lecture seule (sauf exclusion).
CORRECTION_ROLES = ("N1", "N3")
#: Validation d'une demande de publication en deux etapes (circuit P1).
#: La publication directe par N1 passe par ``publish_timetable``.
PUBLICATION_APPROVER_ROLES = ("N3",)
#: Gestion du parc de salles : N3 (supervision). N2 (doyen) est en lecture seule.
ROOM_WRITE_ROLES = ("N3",)

#: Nombre maximal de semaines generees par une serie hebdomadaire.
MAX_SERIES_WEEKS = 30


#: CDC M1 : grille horaire officielle (debut, fin) des six creneaux quotidiens.
TIME_SLOTS = (
    ("08:00", "09:30"),
    ("09:40", "11:10"),
    ("11:20", "12:50"),
    ("13:00", "14:30"),
    ("14:40", "16:10"),
    ("16:20", "17:50"),
)
SLOT_LABELS = tuple(f"{start}-{end}" for start, end in TIME_SLOTS)

#: Pause dejeuner : aucun creneau ne doit la chevaucher.
LUNCH_BREAK = ("12:50", "13:00")

#: RG-01 : semaine universitaire dimanche-jeudi (weekday() Python : lundi = 0).
WEEK_START_WEEKDAY = 6
WORKING_WEEKDAYS = (6, 0, 1, 2, 3)
WEEKEND_WEEKDAYS = (4, 5)
WEEK_DAY_COUNT = 5


class CalendarKind(models.TextChoices):
    """CDC M1 : calendrier academique (jours feries, vacances, Ramadan)."""

    HOLIDAY = "HOLIDAY", "Jour ferie"
    VACATION = "VACATION", "Vacances"
    RAMADAN = "RAMADAN", "Periode de Ramadan"
    EXAM = "EXAM", "Periode d'examens"
    OTHER = "OTHER", "Autre periode"


#: Periodes qui interdisent la generation de seances (le Ramadan reste enseigne).
BLOCKING_CALENDAR_KINDS = (CalendarKind.HOLIDAY, CalendarKind.VACATION)


#: RG-07 : types de salle acceptes par type de seance (contrainte bloquante).
#: ``AUTRE`` est polyvalent ; un TD peut aussi se tenir en amphitheatre.
ALLOWED_ROOM_KINDS = {
    SessionType.CM: (RoomKind.AMPHI, RoomKind.AUTRE),
    SessionType.TD: (RoomKind.SALLE, RoomKind.AMPHI, RoomKind.AUTRE),
    SessionType.TP: (RoomKind.LABO, RoomKind.AUTRE),
}

#: RG-08 : charges quotidiennes au-dela desquelles on avertit sans bloquer.
MAX_TEACHER_DAILY_SESSIONS = 4
MAX_GROUP_DAILY_SESSIONS = 5

#: CDC M1 : grille Ramadan (creneaux raccourcis), modifiable par N1/N2/N3.
RAMADAN_TIME_SLOTS = (
    ("08:00", "09:15"),
    ("09:25", "10:40"),
    ("10:50", "12:05"),
    ("12:15", "13:30"),
    ("13:40", "14:55"),
    ("15:05", "16:20"),
)


class AbsenceKind(models.TextChoices):
    """CDC M3 : absence declaree par l'enseignant ou presumee par le systeme."""

    DECLARED = "DECLARED", "Declaree par l'enseignant"
    PRESUMED = "PRESUMED", "Presumee (presence non ouverte)"


class AbsenceStatus(models.TextChoices):
    DECLARED = "DECLARED", "Declaree"
    PRESUMED = "PRESUMED", "Presumee"
    REGULARIZED = "REGULARIZED", "Regularisee par l'enseignant"
    CONFIRMED = "CONFIRMED", "Confirmee par N1"
    CLEARED = "CLEARED", "Levee par N1"


#: Statuts encore ouverts (une decision N1 reste attendue).
OPEN_ABSENCE_STATUSES = (AbsenceStatus.DECLARED, AbsenceStatus.PRESUMED, AbsenceStatus.REGULARIZED)

#: RG-14 / M3 : absence presumee si la presence n'est pas ouverte a +15 minutes.
PRESUMED_ABSENCE_DELAY_MINUTES = 15

#: M2 / M3 : compteur de generation du QR code. Si aucun QR n'est genere
#: (feuille ouverte + QR demarre) dans les 20 minutes qui suivent le debut
#: de la seance, l'enseignant est declare absent et le departement comme les
#: etudiants sont notifies. Marge volontairement plus large que RG-14 (15 min)
#: pour laisser le temps d'ouvrir l'appel avant de conclure a l'absence.
QR_NO_SHOW_DELAY_MINUTES = 20


class TeacherGrade(models.TextChoices):
    """Grade / statut de l'enseignant (CDC M0 : charge de reference par grade)."""

    PROFESSEUR = "PROFESSEUR", "Professeur"
    MCA = "MCA", "Maitre de conferences classe A"
    MCB = "MCB", "Maitre de conferences classe B"
    MAA = "MAA", "Maitre assistant classe A"
    MAB = "MAB", "Maitre assistant classe B"
    ASSISTANT = "ASSISTANT", "Assistant"
    VACATAIRE = "VACATAIRE", "Vacataire"


#: RG-15 : (CM + TD x ponderation_TD + TP x ponderation_TP) x 1,5 h.
#: Ponderations et charges de reference reglables par l'etablissement (M0).
WORKLOAD_WEIGHTS = {"CM": 1.0, "TD": 1.0, "TP": 0.5}
WORKLOAD_HOUR_FACTOR = 1.5
DEFAULT_WEEKLY_REFERENCE = 10.0
#: Charges hebdomadaires de reference par grade (valeurs par defaut, modifiables).
GRADE_WEEKLY_REFERENCE = {
    TeacherGrade.PROFESSEUR: 8.0,
    TeacherGrade.MCA: 10.0,
    TeacherGrade.MCB: 10.0,
    TeacherGrade.MAA: 12.0,
    TeacherGrade.MAB: 12.0,
    TeacherGrade.ASSISTANT: 12.0,
    TeacherGrade.VACATAIRE: 6.0,
}

#: CDC M5 / TB-04 : volume horaire hebdomadaire offert par une salle
#: (5 jours ouvrables x 6 creneaux x 1,5 h).
ROOM_WEEKLY_OFFER_HOURS = WEEK_DAY_COUNT * len(TIME_SLOTS) * WORKLOAD_HOUR_FACTOR
