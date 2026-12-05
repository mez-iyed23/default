"""Diagnostic de la connexion à la base de données.

Utilisé par la sonde ``/api/v1/health/`` et par les tests de démarrage. Ce
module ne journalise jamais la chaîne de connexion ni le mot de passe.
"""

from __future__ import annotations

import time
from typing import Any

from django.db import connections

__all__ = ["check_database"]


def check_database(alias: str = "default") -> dict[str, Any]:
    """Exécute une requête triviale et retourne un état exploitable.

    Le dictionnaire retourné ne contient que des informations non sensibles :
    moteur, latence, type d'erreur éventuel.
    """
    connection = connections[alias]
    engine = connection.settings_dict.get("ENGINE", "").rsplit(".", 1)[-1]
    started = time.perf_counter()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # noqa: BLE001 - diagnostic, pas de re-raise
        return {
            "ok": False,
            "engine": engine,
            "latency_ms": None,
            "error": type(exc).__name__,
        }
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    return {"ok": True, "engine": engine, "latency_ms": latency_ms, "error": None}
