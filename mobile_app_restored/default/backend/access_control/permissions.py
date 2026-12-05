"""Controle d'acces du depot de ressources (R-03).

Toutes les decisions passent par ``authorization.services`` (P1) : ce module ne
lit aucune table de roles et ne connait que des codes de role stables.

Regles appliquees :

* A1 (Etudiant) : lecture des ressources d'un module uniquement s'il est
  inscrit a l'un des groupes de ce module — sinon HTTP 403 ;
* A2 (Enseignant) : lecture de tout module, depot de ressources ;
* N1 / N2 / N3 : lecture de tout module et des statistiques (matrice RBAC) ;
* A3 : aucun acces au depot pedagogique ;
* comptes staff/superuser : acces complet.
"""

from rest_framework.exceptions import PermissionDenied

from authorization.services import role_codes_for

from .models import Enrollment


class Role:
    """Codes de role P1 utilises par M3 (aucune attribution propre)."""

    ETUDIANT = "A1"
    ENSEIGNANT = "A2"
    ATS = "A3"
    A3 = "A3"
    N1 = "N1"
    N2 = "N2"
    N3 = "N3"


#: Roles qui lisent tout le depot et ses statistiques.
ROLES_ENCADREMENT = frozenset({Role.ENSEIGNANT, Role.N1, Role.N2, Role.N3})

MESSAGE_NON_INSCRIT = "Acces refuse : vous n'etes pas inscrit a ce module."
MESSAGE_RESERVE_ENSEIGNANT = "Acces refuse : seul un enseignant (A2) peut deposer une ressource."
MESSAGE_STATISTIQUES_RESERVEES = (
    "Acces refuse : les statistiques sont reservees a l'encadrement (A2, N1, N2, N3)."
)
MESSAGE_EPINGLAGE_RESERVE = (
    "Acces refuse : seul un enseignant (A2) peut epingler une ressource."
)
MESSAGE_SUPPRESSION_RESERVEE = (
    "Acces refuse : seul l'enseignant ayant depose la ressource peut la supprimer."
)
MESSAGE_RESSOURCE_NON_DISPONIBLE = "Cette ressource n'est pas encore disponible."


def roles_utilisateur(user) -> set[str]:
    """Codes des roles actifs du compte (source unique : autorisation P1).

    Si ``role_grants`` a ete precharge, aucune requete supplementaire n'est
    emise : les listes gardent un nombre constant de requetes.
    """
    if not user or not user.is_authenticated:
        return set()
    precharges = getattr(user, "_prefetched_objects_cache", {}).get("role_grants")
    if precharges is not None:
        return {
            grant.role.code for grant in precharges if grant.is_active
        }
    return set(role_codes_for(user))


def est_enseignant(user) -> bool:
    return Role.ENSEIGNANT in roles_utilisateur(user)


def est_etudiant(user) -> bool:
    return Role.ETUDIANT in roles_utilisateur(user)


def est_autorite(user) -> bool:
    """N1 / N2 / N3 : lecture etendue des ressources et des statistiques."""
    return bool(roles_utilisateur(user) & {Role.N1, Role.N2, Role.N3})


def role_principal(user):
    """Role dominant d'un compte pour l'affichage des auteurs (R-06)."""
    roles = roles_utilisateur(user)
    for code in (Role.ENSEIGNANT, Role.N1, Role.N2, Role.N3, Role.ETUDIANT, Role.ATS):
        if code in roles:
            return code
    return None


def est_enseignant_ou_staff(user) -> bool:
    """Enseignant (A2), autorite (N1/N2/N3) ou compte d'administration."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser:
        return True
    return bool(roles_utilisateur(user) & ROLES_ENCADREMENT)


def est_inscrit_au_module(user, module) -> bool:
    """Vrai si l'etudiant appartient a au moins un groupe du module."""
    if not user or not user.is_authenticated or module is None:
        return False
    return Enrollment.objects.filter(etudiant=user, groupe__module=module).exists()


def peut_consulter_module(user, module) -> bool:
    if not user or not user.is_authenticated or module is None:
        return False
    if user.is_staff or user.is_superuser:
        return True
    if roles_utilisateur(user) & ROLES_ENCADREMENT:
        return True
    return est_inscrit_au_module(user, module)


def peut_deposer_dans_module(user, module) -> bool:
    """Seul un enseignant (A2) — ou un administrateur — peut deposer."""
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
    """Publication planifiee : les A1 ne voient pas une ressource avant sa date."""
    if est_enseignant_ou_staff(user):
        return
    if getattr(resource, "est_publie", True):
        return
    raise PermissionDenied(MESSAGE_RESSOURCE_NON_DISPONIBLE)


def verifier_epinglage(user):
    """Epinglage strictement reserve aux enseignants (A2) et au staff."""
    if not est_enseignant_ou_staff(user):
        raise PermissionDenied(MESSAGE_EPINGLAGE_RESERVE)


def verifier_suppression_ressource(user, resource):
    """Suppression reservee au deposant (A2) et aux comptes staff/superuser."""
    if not user or not user.is_authenticated:
        raise PermissionDenied(MESSAGE_SUPPRESSION_RESERVEE)
    if user.is_staff or user.is_superuser:
        return
    if resource.uploaded_by_id != user.pk:
        raise PermissionDenied(MESSAGE_SUPPRESSION_RESERVEE)


def verifier_statistiques_module(user, module=None):
    """R-05 : statistiques reservees a l'encadrement (A2, N1, N2, N3) et au staff."""
    if not est_enseignant_ou_staff(user):
        raise PermissionDenied(MESSAGE_STATISTIQUES_RESERVEES)
