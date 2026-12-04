"""Détection des conflits d'emploi du temps (E-02) et vérification R13 (E-03).

Un conflit est détecté lorsque deux séances se chevauchent dans le même créneau
et le même semestre, et partagent au moins une ressource : l'enseignant, la
salle, ou le groupe d'étudiants.

Une séance récurrente (``date_ponctuelle`` vide) a lieu chaque semaine ; une
séance ponctuelle n'a lieu qu'à sa date. Deux séances se chevauchent donc si :

* les deux sont ponctuelles : même date ;
* une seule est ponctuelle : le jour de la semaine de la date correspond à
  l'autre séance ;
* les deux sont récurrentes : même jour de la semaine.
"""

from datetime import timedelta

from .models import Seance, StatutSeance

ACTIVE_STATUS = (StatutSeance.BROUILLON, StatutSeance.PUBLIEE, StatutSeance.RATTRAPAGE)

LIBELLES_RESSOURCES = {
    "enseignant": "Enseignant",
    "salle": "Salle",
    "groupe": "Groupe",
}


def se_chevauchent(a_jour, a_date, b_jour, b_date) -> bool:
    if a_date and b_date:
        return a_date == b_date
    if a_date:
        return a_date.weekday() == b_jour
    if b_date:
        return b_date.weekday() == a_jour
    return a_jour == b_jour


def creneaux_chevauchants(a, b) -> bool:
    """Les créneaux fixes ne se chevauchent pas s'ils sont identiques ; sinon on compare les heures."""
    if a.pk and b.pk and a.pk == b.pk:
        return True
    return a.heure_debut < b.heure_fin and b.heure_debut < a.heure_fin


def seances_en_chemin(candidat, exclure_pk=None):
    """Séances du même semestre, même créneau, susceptibles de chevaucher ``candidat``."""
    qs = (
        Seance.objects.filter(
            semestre_id=candidat.semestre_id,
            statut__in=ACTIVE_STATUS,
        )
        .exclude(pk=exclure_pk or candidat.pk or 0)
        .select_related("module", "groupe", "enseignant", "salle", "creneau")
    )
    return [
        seance
        for seance in qs
        if creneaux_chevauchants(seance.creneau, candidat.creneau)
        and se_chevauchent(
            candidat.jour, candidat.date_ponctuelle, seance.jour, seance.date_ponctuelle
        )
    ]


def _conflit(ressource, seance, candidat) -> dict:
    if ressource == "enseignant":
        details = seance.enseignant.get_full_name() or seance.enseignant.username
    elif ressource == "salle":
        details = seance.salle.code
    else:
        details = str(seance.groupe) if seance.groupe else "promotion"
    return {
        "ressource": ressource,
        "message": (
            f"Conflit de {LIBELLES_RESSOURCES[ressource].lower()} : "
            f"{details} déjà occupé sur ce créneau."
        ),
        "seance_id": seance.pk,
        "seance": str(seance),
        "module": seance.module.code,
        "enseignant": seance.enseignant.get_full_name() or seance.enseignant.username,
        "salle": seance.salle.code,
        "groupe": str(seance.groupe) if seance.groupe else None,
        "jour": seance.get_jour_display(),
        "date_ponctuelle": seance.date_ponctuelle,
    }


def detecter_conflits(candidat, exclure_pk=None) -> list[dict]:
    """Conflits enseignant / salle / groupe pour la séance candidate (E-02)."""
    conflits = []
    for seance in seances_en_chemin(candidat, exclure_pk=exclure_pk):
        if seance.enseignant_id == candidat.enseignant_id:
            conflits.append(_conflit("enseignant", seance, candidat))
        if seance.salle_id == candidat.salle_id:
            conflits.append(_conflit("salle", seance, candidat))
        if (
            candidat.groupe_id
            and seance.groupe_id
            and seance.groupe_id == candidat.groupe_id
        ):
            conflits.append(_conflit("groupe", seance, candidat))
    return conflits


def conflits_du_semestre(semestre) -> list[dict]:
    """Scan complet d'un semestre : toutes les paires en conflit, pour contrôle avant publication."""
    seances = list(
        Seance.objects.filter(semestre=semestre, statut__in=ACTIVE_STATUS)
        .select_related("module", "groupe", "enseignant", "salle", "creneau")
        .order_by("jour", "creneau__ordre")
    )
    vus = set()
    conflits = []
    for index, gauche in enumerate(seances):
        for droite in seances[index + 1 :]:
            if not creneaux_chevauchants(gauche.creneau, droite.creneau):
                continue
            if not se_chevauchent(
                gauche.jour, gauche.date_ponctuelle, droite.jour, droite.date_ponctuelle
            ):
                continue
            ressources = []
            if gauche.enseignant_id == droite.enseignant_id:
                ressources.append("enseignant")
            if gauche.salle_id == droite.salle_id:
                ressources.append("salle")
            if gauche.groupe_id and gauche.groupe_id == droite.groupe_id:
                ressources.append("groupe")
            for ressource in ressources:
                cle = (ressource, min(gauche.pk, droite.pk), max(gauche.pk, droite.pk))
                if cle in vus:
                    continue
                vus.add(cle)
                conflits.append(
                    {
                        "ressource": ressource,
                        "message": (
                            f"Conflit de {LIBELLES_RESSOURCES[ressource].lower()} "
                            f"entre « {gauche} » et « {droite} »."
                        ),
                        "seance_ids": [gauche.pk, droite.pk],
                        "jour": gauche.get_jour_display(),
                        "creneau": str(gauche.creneau),
                    }
                )
    return conflits


def bornes_semaine(date_reference):
    """Lundi et dimanche de la semaine ISO contenant ``date_reference``."""
    lundi = date_reference - timedelta(days=date_reference.weekday())
    return lundi, lundi + timedelta(days=6)


def seance_dans_semaine(seance, lundi, dimanche) -> bool:
    if seance.date_ponctuelle:
        return lundi <= seance.date_ponctuelle <= dimanche
    date_occurrence = lundi + timedelta(days=seance.jour)
    return lundi <= date_occurrence <= dimanche and (
        seance.semestre.date_debut <= date_occurrence <= seance.semestre.date_fin
    )
