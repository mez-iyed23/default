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
ADMIN_ROLES = ("N1", "N2", "N3")
#: Corrections d'un emploi du temps publie et validation des publications
#: (alignes sur ``workflows.APPROVER_ROLES['schedule_publication']``).
CORRECTION_ROLES = ("N2", "N3")
ROOM_WRITE_ROLES = ("N2", "N3")

#: Nombre maximal de semaines generees par une serie hebdomadaire.
MAX_SERIES_WEEKS = 30
