"""Constantes partagees du module P3 (presences).

Les codes de role sont ceux du socle P1 (``authorization.Role.Code``) :
A1 etudiant, A2 enseignant, A3 appui technique, N1 departement, N2 faculte,
N3 rectorat. Aucun modele de role n'est declare ici.
"""


class Role:
    STUDENT = "A1"
    TEACHER = "A2"
    ATS = "A3"
    N1 = "N1"
    N2 = "N2"
    N3 = "N3"
    #: Pseudo-code reserve au superutilisateur Django (aucune attribution).
    ADMIN = "ADMIN"


class AttendanceMethod:
    MANUAL = "MANUAL"
    QR = "QR"


ATTENDANCE_METHOD_CHOICES = [
    (AttendanceMethod.MANUAL, "Manuel (presentiel)"),
    (AttendanceMethod.QR, "QR code"),
]


class SessionStatus:
    OPEN = "OPEN"
    CLOSED = "CLOSED"


SESSION_STATUS_CHOICES = [
    (SessionStatus.OPEN, "Ouverte"),
    (SessionStatus.CLOSED, "Fermee"),
]


class AttendanceStatus:
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"


ATTENDANCE_STATUS_CHOICES = [
    (AttendanceStatus.PRESENT, "Present"),
    (AttendanceStatus.ABSENT, "Absent"),
]


class AbsenceState:
    """Etat de l'absence, recalcule a chaque decision de justification."""

    NONE = "NONE"
    PENDING = "PENDING"
    JUSTIFIED = "JUSTIFIED"
    UNJUSTIFIED = "UNJUSTIFIED"


ABSENCE_STATE_CHOICES = [
    (AbsenceState.NONE, "Sans objet"),
    (AbsenceState.PENDING, "Justificatif en attente"),
    (AbsenceState.JUSTIFIED, "Absence justifiee"),
    (AbsenceState.UNJUSTIFIED, "Absence non justifiee"),
]


class JustificationStatus:
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


JUSTIFICATION_STATUS_CHOICES = [
    (JustificationStatus.PENDING, "En attente"),
    (JustificationStatus.ACCEPTED, "Acceptee"),
    (JustificationStatus.REJECTED, "Rejetee"),
]


class AlertLevel:
    UNJUSTIFIED_WARNING = "UNJUSTIFIED_WARNING"
    UNJUSTIFIED_ALERT = "UNJUSTIFIED_ALERT"
    JUSTIFIED_ALERT = "JUSTIFIED_ALERT"


ALERT_LEVEL_CHOICES = [
    (AlertLevel.UNJUSTIFIED_WARNING, "Avertissement absences non justifiees"),
    (AlertLevel.UNJUSTIFIED_ALERT, "Alerte absences non justifiees"),
    (AlertLevel.JUSTIFIED_ALERT, "Alerte absences justifiees"),
]


class AlertAudience:
    STUDENT = "STUDENT"
    DEPARTMENT = "DEPARTMENT"


ALERT_AUDIENCE_CHOICES = [
    (AlertAudience.STUDENT, "Etudiant"),
    (AlertAudience.DEPARTMENT, "Departement / Faculte"),
]


class AlertReviewStatus:
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


ALERT_REVIEW_STATUS_CHOICES = [
    (AlertReviewStatus.PENDING, "En attente"),
    (AlertReviewStatus.APPROVED, "Approuvee"),
    (AlertReviewStatus.REJECTED, "Rejetee"),
]


class ExclusionStatus:
    PROPOSED = "PROPOSED"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"


EXCLUSION_STATUS_CHOICES = [
    (ExclusionStatus.PROPOSED, "Proposee par le departement"),
    (ExclusionStatus.CONFIRMED, "Confirmee par la faculte"),
    (ExclusionStatus.REJECTED, "Rejetee par la faculte"),
]


class ProgresSyncStatus:
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


PROGRES_SYNC_STATUS_CHOICES = [
    (ProgresSyncStatus.PENDING, "En attente"),
    (ProgresSyncStatus.SENT, "Envoye"),
    (ProgresSyncStatus.FAILED, "Echec"),
    (ProgresSyncStatus.SKIPPED, "Ignore"),
]


class SessionType:
    """Type de seance (meme vocabulaire que M1, sans dependance a son code)."""

    CM = "CM"
    TD = "TD"
    TP = "TP"


SESSION_TYPE_CHOICES = [
    (SessionType.CM, "Cours magistral"),
    (SessionType.TD, "Travaux diriges"),
    (SessionType.TP, "Travaux pratiques"),
]


#: RG-12 : seuil par defaut. Avertissement a la 5e absence comptee, alerte
#: au-dela (6e). Reglable par module par N1 (``ModuleAbsencePolicy``).
DEFAULT_ABSENCE_THRESHOLD = 5

#: RG-10 : le jeton QR tourne toutes les 20 secondes.
QR_ROTATION_SECONDS = 20
QR_TOKEN_SEPARATOR = "."
