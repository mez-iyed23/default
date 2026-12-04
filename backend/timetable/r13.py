"""Contrôle de disponibilité des salles via le module R13 (simulé, E-03).

Deux modes :

* ``R13_BASE_URL`` configuré : appel HTTP du mock R13 (timeout court) ;
* sinon : le mock local embarqué (``timetable.mocks``) est interrogé en direct.

En cas d'indisponibilité du service externe, on bascule en **mode dégradé** :
le contrôle local reste appliqué et l'appelant reçoit ``source="degrade"`` pour
l'afficher clairement (exigence de résilience).
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from django.conf import settings

from .models import StatutSalle

MOTIF_MAINTENANCE = "Salle en maintenance (R13) : réservation refusée."
MOTIF_DEGRADE = "R13 injoignable : contrôle local appliqué (mode dégradé)."


@dataclass
class ResultatR13:
    disponible: bool
    motif: str = ""
    source: str = "local"

    @property
    def degrade(self) -> bool:
        return self.source == "degrade"


def disponibilite_locale(salle, jour, creneau, date_ponctuelle=None) -> ResultatR13:
    """Règle du mock : une salle en maintenance est refusée sur tout créneau."""
    if salle.statut == StatutSalle.MAINTENANCE:
        return ResultatR13(False, MOTIF_MAINTENANCE, source="local")
    if salle.capacite <= 0:
        return ResultatR13(False, "Salle sans capacité déclarée.", source="local")
    return ResultatR13(True, "", source="local")


def _url_base() -> str:
    return str(getattr(settings, "R13_BASE_URL", "") or "").strip().rstrip("/")


def _appel_http(salle, jour, creneau, date_ponctuelle) -> ResultatR13 | None:
    base = _url_base()
    if not base:
        return None
    parametres = {
        "jour": jour,
        "creneau": creneau.pk,
        "heure_debut": creneau.heure_debut.strftime("%H:%M"),
        "heure_fin": creneau.heure_fin.strftime("%H:%M"),
    }
    if date_ponctuelle:
        parametres["date"] = date_ponctuelle.isoformat()
    url = f"{base}/salles/{urllib.parse.quote(salle.code)}/disponibilite/?" + (
        urllib.parse.urlencode(parametres)
    )
    try:
        with urllib.request.urlopen(url, timeout=2.5) as reponse:  # noqa: S310 (URL configurée)
            donnees = json.loads(reponse.read().decode("utf-8"))
        return ResultatR13(
            disponible=bool(donnees.get("disponible", True)),
            motif=str(donnees.get("motif", "")),
            source="r13",
        )
    except (urllib.error.URLError, OSError, ValueError, TimeoutError):
        # Service externe indisponible : on retombe sur le contrôle local.
        return None


def verifier_disponibilite(salle, jour, creneau, date_ponctuelle=None) -> ResultatR13:
    resultat = _appel_http(salle, jour, creneau, date_ponctuelle)
    if resultat is not None:
        return resultat

    local = disponibilite_locale(salle, jour, creneau, date_ponctuelle)
    if _url_base():
        # R13 est configuré mais ne répond pas : mode dégradé annoncé à l'utilisateur.
        return ResultatR13(local.disponible, MOTIF_DEGRADE, source="degrade")
    return local
