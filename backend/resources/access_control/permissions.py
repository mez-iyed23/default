"""Contrôle d'accès côté serveur (R-03).

Règles appliquées :

* A1 (Étudiant) : lecture des ressources d'un module uniquement s'il est
  inscrit à l'un des groupes de ce module — sinon HTTP 403.
* A2 (Enseignant) : lecture de tout module et dépôt de ressources.
* Comptes staff/superuser : accès complet.
"""

from rest_framework.exceptions import PermissionDenied

from .models import Enrollment, Role, UserRole

MESSAGE_NON_INSCRIT = "Accès refusé : vous n'êtes pas inscrit à ce module."
MESSAGE_RESERVE_ENSEIGNANT = "Accès refusé : seul un enseignant (A2) peut déposer une ressource."
MESSAGE_STATISTIQUES_RESERVEES = (
    "Accès refusé : les statistiques de consultation sont réservées aux enseignants (A2)."
)
MESSAGE_EPINGLAGE_RESERVE = (
    "Accès refusé : seul un enseignant (A2) peut épingler une ressource."
)
MESSAGE_SUPPRESSION_RESERVEE = (
    "Accès refusé : seul l'enseignant ayant déposé la ressource peut la supprimer."
)
MESSAGE_RESSOURCE_NON_DISPONIBLE = "Cette ressource n'est pas encore disponible."


def roles_utilisateur(user) -> set[str]:
    """Rôles du compte, sans requête si ``role_assignments`` a été préchargé."""
    if not user or not user.is_authenticated:
        return set()
    precharges = getattr(user, "_prefetched_objects_cache", {}).get("role_assignments")
    if precharges is not None:
        return {attribution.role for attribution in precharges}
    return set(UserRole.objects.filter(user=user).values_list("role", flat=True))


def est_enseignant(user) -> bool:
    return Role.ENSEIGNANT in roles_utilisateur(user)


def est_etudiant(user) -> bool:
    return Role.ETUDIANT in roles_utilisateur(user)


def role_principal(user):
    """Rôle dominant d'un compte : « A2 », « A1 » ou None (R-06 : affichage des auteurs)."""
    roles = roles_utilisateur(user)
    if Role.ENSEIGNANT in roles:
        return Role.ENSEIGNANT
    if Role.ETUDIANT in roles:
        return Role.ETUDIANT
    return None


def est_enseignant_ou_staff(user) -> bool:
    """Vrai pour un enseignant (A2) ou un compte d'administration."""
    if not user or not user.is_authenticated:
        return False
    return bool(user.is_staff or user.is_superuser or est_enseignant(user))


def est_inscrit_au_module(user, module) -> bool:
    """Vrai si l'étudiant appartient à au moins un groupe du module."""
    if not user or not user.is_authenticated or module is None:
        return False
    return Enrollment.objects.filter(etudiant=user, groupe__module=module).exists()


def peut_consulter_module(user, module) -> bool:
    if not user or not user.is_authenticated or module is None:
        return False
    if user.is_staff or user.is_superuser:
        return True
    if est_enseignant(user):
        return True
    return est_inscrit_au_module(user, module)


def peut_deposer_dans_module(user, module) -> bool:
    """Seul un enseignant (A2) — ou un administrateur — peut déposer."""
    if not user or not user.is_authenticated or module is None:
        return False
    if user.is_staff or user.is_superuser:
        return True
    return est_enseignant(user)


def verifier_consultation_module(user, module):
    if not peut_consulter_module(user, module):
        raise PermissionDenied(MESSAGE_NON_INSCRIT)


def verifier_depot_module(user, module):
    if not peut_deposer_dans_module(user, module):
        raise PermissionDenied(MESSAGE_RESERVE_ENSEIGNANT)


def verifier_publication(user, resource):
    """Publication planifiée : les A1 ne voient pas une ressource avant sa date."""
    if est_enseignant_ou_staff(user):
        return
    if getattr(resource, "est_publie", True):
        return
    raise PermissionDenied(MESSAGE_RESSOURCE_NON_DISPONIBLE)


def verifier_epinglage(user):
    """Épinglage strictement réservé aux enseignants (A2) et au staff."""
    if not est_enseignant_ou_staff(user):
        raise PermissionDenied(MESSAGE_EPINGLAGE_RESERVE)


def verifier_suppression_ressource(user, resource):
    """Suppression réservée au déposant (A2) et aux comptes staff/superuser."""
    if not user or not user.is_authenticated:
        raise PermissionDenied(MESSAGE_SUPPRESSION_RESERVEE)
    if user.is_staff or user.is_superuser:
        return
    if resource.uploaded_by_id != user.pk:
        raise PermissionDenied(MESSAGE_SUPPRESSION_RESERVEE)


def verifier_statistiques_module(user, module=None):
    """R-05 : statistiques strictement réservées aux enseignants (A2) et au staff."""
    if not est_enseignant_ou_staff(user):
        raise PermissionDenied(MESSAGE_STATISTIQUES_RESERVEES)
