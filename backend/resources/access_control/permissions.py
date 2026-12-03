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


def roles_utilisateur(user) -> set[str]:
    if not user or not user.is_authenticated:
        return set()
    return set(UserRole.objects.filter(user=user).values_list("role", flat=True))


def est_enseignant(user) -> bool:
    return Role.ENSEIGNANT in roles_utilisateur(user)


def est_etudiant(user) -> bool:
    return Role.ETUDIANT in roles_utilisateur(user)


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
