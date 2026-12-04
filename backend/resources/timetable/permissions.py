"""Droits d'accès du module emploi du temps (matrice RBAC du CDC v6).

Consultation : A1, A2, A3 (lecture seule), N1, N2, N3. N4 est exclu.
Gestion (création, validation, publication) : N1 uniquement (+ comptes staff).
"""

from rest_framework.exceptions import PermissionDenied

from access_control.models import Role
from access_control.permissions import roles_utilisateur

ROLES_CONSULTATION = {
    Role.ETUDIANT,
    Role.ENSEIGNANT,
    Role.A3,
    Role.N1,
    Role.N2,
    Role.N3,
}

MESSAGE_CONSULTATION_REFUSEE = (
    "Accès refusé : votre profil n'a pas accès à l'emploi du temps."
)
MESSAGE_GESTION_REFUSEE = (
    "Accès refusé : seul le département (N1) gère l'emploi du temps."
)
MESSAGE_DEMANDE_REFUSEE = (
    "Accès refusé : une demande ne peut être déposée que par l'enseignant de la "
    "séance ou par le département (N1)."
)


def est_staff(user) -> bool:
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def est_n1(user) -> bool:
    return est_staff(user) or Role.N1 in roles_utilisateur(user)


def peut_consulter(user) -> bool:
    if not user or not user.is_authenticated:
        return False
    return est_staff(user) or bool(roles_utilisateur(user) & ROLES_CONSULTATION)


def est_lecture_seule_logistique(user) -> bool:
    """A3 (support logistique) consulte tout mais ne modifie rien (◎ dans la matrice)."""
    roles = roles_utilisateur(user)
    return Role.A3 in roles and not est_n1(user)


def verifier_consultation(user):
    if not peut_consulter(user):
        raise PermissionDenied(MESSAGE_CONSULTATION_REFUSEE)


def verifier_gestion(user):
    if not est_n1(user):
        raise PermissionDenied(MESSAGE_GESTION_REFUSEE)
