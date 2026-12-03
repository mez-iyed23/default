"""Statistiques de consultation d'une ressource (R-05).

Un « étudiant unique » est un compte de rôle A1 inscrit à un groupe du module
et ayant téléchargé au moins une version. Le taux de visualisation compare ces
étudiants aux étudiants actuellement inscrits au module.
"""

from django.db.models import Count

from access_control.models import Enrollment, Role


def etudiants_inscrits_du_module(module) -> set[int]:
    """Identifiants des étudiants (A1) inscrits à au moins un groupe du module."""
    return set(
        Enrollment.objects.filter(
            groupe__module=module,
            etudiant__role_assignments__role=Role.ETUDIANT,
        ).values_list("etudiant_id", flat=True)
    )


def statistiques_ressource(resource) -> dict:
    """Agrège les consultations d'une ressource et calcule le taux de visualisation."""
    from .models import ResourceConsultation

    consultations = ResourceConsultation.objects.filter(resource=resource)
    total_telechargements = consultations.count()

    inscrits = etudiants_inscrits_du_module(resource.module)
    etudiants_ayant_telecharge = set(
        consultations.filter(user__role_assignments__role=Role.ETUDIANT).values_list(
            "user_id", flat=True
        )
    )
    etudiants_uniques = len(etudiants_ayant_telecharge & inscrits)
    total_etudiants_inscrits = len(inscrits)

    if total_etudiants_inscrits > 0:
        taux_visualisation = round(
            (etudiants_uniques / total_etudiants_inscrits) * 100, 1
        )
    else:
        taux_visualisation = 0.0

    compteurs = {
        ligne["version_id"]: ligne["total"]
        for ligne in consultations.values("version_id").annotate(total=Count("id"))
    }
    par_version = [
        {
            "version": f"v{version.version_number}",
            "telechargements": compteurs.get(version.pk, 0),
        }
        for version in resource.versions.order_by("version_number")
    ]

    return {
        "resource_id": resource.pk,
        "titre": resource.titre,
        "total_telechargements": total_telechargements,
        "etudiants_uniques": etudiants_uniques,
        "total_etudiants_inscrits": total_etudiants_inscrits,
        "taux_visualisation": taux_visualisation,
        "par_version": par_version,
    }
