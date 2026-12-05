"""Erreurs HTTP du module presences (messages en francais)."""
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError


class DuplicateAttendance(APIException):
    status_code = 409
    default_detail = "Une presence est deja enregistree pour cet etudiant sur cette seance."
    default_code = "DUPLICATE_ATTENDANCE"


class SessionClosed(APIException):
    status_code = 409
    default_detail = "Cette feuille de presence est fermee."
    default_code = "SESSION_CLOSED"


class AttendanceWindowClosed(APIException):
    """RG-09 : hors de la fenetre [debut de seance, debut + 15 minutes]."""

    status_code = 409
    default_detail = (
        "Le pointage n'est autorise que du debut de la seance a 15 minutes apres."
    )
    default_code = "ATTENDANCE_WINDOW_CLOSED"


class InvalidQrToken(APIException):
    status_code = 400
    default_detail = "QR code invalide ou expire."
    default_code = "INVALID_QR_TOKEN"


class QrNotStarted(APIException):
    status_code = 409
    default_detail = "Aucune session QR n'est ouverte pour cette seance."
    default_code = "QR_NOT_STARTED"


class TeacherDeclaredAbsent(APIException):
    """M2/M3 : le compteur QR a expire, l'enseignant est declare absent."""

    status_code = 409
    default_detail = (
        "Vous avez ete declare absent pour cette seance (compteur QR ecoule). "
        "Reinitialisez le compteur pour generer un QR."
    )
    default_code = "TEACHER_DECLARED_ABSENT"


class NotInGroup(PermissionDenied):
    default_detail = "Cet etudiant n'appartient pas au groupe de la seance."
    default_code = "NOT_IN_GROUP"


class DeadlinePassed(ValidationError):
    default_detail = "Le delai de 3 jours pour deposer un justificatif est depasse."
    default_code = "JUSTIFICATION_DEADLINE_PASSED"

    def __init__(self, detail=None):
        super().__init__(detail or {"detail": self.default_detail}, code=self.default_code)


class InvalidJustificationFile(ValidationError):
    default_code = "INVALID_JUSTIFICATION_FILE"

    def __init__(self, message: str):
        super().__init__({"document": [message]}, code=self.default_code)
