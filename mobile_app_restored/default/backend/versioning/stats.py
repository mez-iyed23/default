"""Statistiques de consultation d'une ressource (R-05).

Un « étudiant unique » est un compte de rôle A1 inscrit à un groupe du module
et ayant téléchargé au moins une version. Le taux de visualisation compare ces
étudiants aux étudiants actuellement inscrits au module.
"""

from django.db.models import Count

from access_control.models import Enrollment

ROLE_ETUDIANT = "A1"


def etudiants_inscrits_du_module(module) -> set[int]:
    """Identifiants des étudiants (A1) inscrits à au moins un groupe du module."""
    return set(
        Enrollment.objects.filter(
            groupe__module=module,
            etudiant__role_grants__role__code=ROLE_ETUDIANT,
            etudiant__role_grants__is_active=True,
        ).values_list("etudiant_id", flat=True)
    )


def statistiques_pour_ressources(ressources) -> dict[int, dict]:
    """Statistiques de plusieurs ressources en un nombre constant de requêtes.

    Utilisé par la liste : les agrégats sont regroupés par ressource côté base
    au lieu d'être recalculés pour chaque élément (pas de N+1).
    """
    from .models import ResourceConsultation, ResourceVersion

    ressources = list(ressources)
    if not ressources:
        return {}

    identifiants = [resource.pk for resource in ressources]
    modules = {resource.module_id for resource in ressources}

    inscrits_par_module = {module_id: set() for module_id in modules}
    for ligne in (
        Enrollment.objects.filter(
            groupe__module_id__in=modules,
            etudiant__role_grants__role__code=ROLE_ETUDIANT,
            etudiant__role_grants__is_active=True,
        )
        .values("groupe__module_id", "etudiant_id")
        .distinct()
    ):
        inscrits_par_module[ligne["groupe__module_id"]].add(ligne["etudiant_id"])

    consultations = ResourceConsultation.objects.filter(resource_id__in=identifiants)
    totaux = {
        ligne["resource_id"]: ligne["total"]
        for ligne in consultations.values("resource_id").annotate(total=Count("id"))
    }
    compteurs_version = {
        (ligne["resource_id"], ligne["version_id"]): ligne["total"]
        for ligne in consultations.values("resource_id", "version_id").annotate(
            total=Count("id")
        )
    }

    telechargeurs = {}
    for ligne in (
        consultations.filter(
            user__role_grants__role__code=ROLE_ETUDIANT,
            user__role_grants__is_active=True,
        )
        .values("resource_id", "user_id")
        .distinct()
    ):
        telechargeurs.setdefault(ligne["resource_id"], set()).add(ligne["user_id"])

    versions_par_ressource = {}
    for ligne in ResourceVersion.objects.filter(resource_id__in=identifiants).values(
        "resource_id", "id", "version_number"
    ):
        versions_par_ressource.setdefault(ligne["resource_id"], []).append(
            (ligne["version_number"], ligne["id"])
        )

    resultat = {}
    for resource in ressources:
        inscrits = inscrits_par_module.get(resource.module_id, set())
        etudiants_uniques = len(telechargeurs.get(resource.pk, set()) & inscrits)
        total_etudiants_inscrits = len(inscrits)

        if total_etudiants_inscrits > 0:
            taux_visualisation = round(
                (etudiants_uniques / total_etudiants_inscrits) * 100, 1
            )
        else:
            taux_visualisation = 0.0

        resultat[resource.pk] = {
            "resource_id": resource.pk,
            "titre": resource.titre,
            "total_telechargements": totaux.get(resource.pk, 0),
            "etudiants_uniques": etudiants_uniques,
            "total_etudiants_inscrits": total_etudiants_inscrits,
            "taux_visualisation": taux_visualisation,
            "par_version": [
                {
                    "version": f"v{numero}",
                    "telechargements": compteurs_version.get((resource.pk, version_id), 0),
                }
                for numero, version_id in sorted(versions_par_ressource.get(resource.pk, []))
            ],
        }

    return resultat


def statistiques_ressource(resource) -> dict:
    """Agrège les consultations d'une ressource et calcule le taux de visualisation."""
    return statistiques_pour_ressources([resource])[resource.pk]
