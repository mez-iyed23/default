"""Client PROGRES.

PROGRES est le système qui **fournit** les étudiants. Le contrat simulé est :

``GET students.list``
    Paramètres : ``page``, ``page_size``, ``program_code`` (optionnel).
    Réponse : ``{"items": [...], "page": 1, "page_size": 50, "total": 6,
    "has_next": false}``.

``GET students.get``
    Paramètres : ``progres_id``. Réponse : une fiche étudiant.

``GET health``
    Réponse : ``{"status": "ok", "service": "progres-mock"}``.

Une fiche contient au minimum ``progres_id``, ``matricule``, ``first_name``,
``last_name``. Toute fiche incomplète est rejetée : on ne « devine » jamais une
identité.
"""

from __future__ import annotations

from typing import Any

from core.exceptions import IntegrationError

from ..base import BaseIntegrationClient
from ..models import IntegrationProvider

__all__ = ["ProgresClient", "parse_student"]

REQUIRED_STUDENT_FIELDS: tuple[str, ...] = (
    "progres_id",
    "matricule",
    "first_name",
    "last_name",
)


def parse_student(raw: dict) -> dict:
    """Valide et normalise une fiche étudiant PROGRES.

    Lève ``IntegrationError`` si un champ d'identité obligatoire manque.
    """
    if not isinstance(raw, dict):
        raise IntegrationError("Fiche étudiant PROGRES invalide (objet attendu).")

    missing = [
        field
        for field in REQUIRED_STUDENT_FIELDS
        if not str(raw.get(field) or "").strip()
    ]
    if missing:
        raise IntegrationError(
            "Fiche étudiant PROGRES incomplète.",
            details={
                "missing_fields": missing,
                "progres_id": raw.get("progres_id"),
            },
        )

    return {
        "progres_id": str(raw["progres_id"]).strip(),
        "matricule": str(raw["matricule"]).strip().replace(" ", "").upper(),
        "first_name": str(raw["first_name"]).strip(),
        "last_name": str(raw["last_name"]).strip(),
        "email": (str(raw.get("email") or "").strip().lower() or None),
        "program_code": (str(raw.get("program_code") or "").strip() or None),
        "level": raw.get("level"),
    }


class ProgresClient(BaseIntegrationClient):
    """Accès en lecture au référentiel étudiant PROGRES."""

    provider = IntegrationProvider.PROGRES

    def health(self) -> dict:
        return self.call("health", {}, method="GET")

    def list_students(
        self,
        *,
        page: int = 1,
        page_size: int | None = None,
        program_code: str | None = None,
    ) -> dict:
        """Retourne une page d'étudiants (réponse brute validée)."""
        from django.conf import settings

        payload: dict[str, Any] = {
            "page": max(1, int(page)),
            "page_size": page_size or settings.PROGRES.get("PAGE_SIZE", 50),
        }
        if program_code:
            payload["program_code"] = program_code

        data = self.call("students.list", payload, method="GET")
        if not isinstance(data, dict) or "items" not in data:
            raise IntegrationError(
                "Réponse PROGRES inattendue : clé « items » absente.",
                details={"operation": "students.list"},
            )
        if not isinstance(data["items"], list):
            raise IntegrationError(
                "Réponse PROGRES inattendue : « items » doit être une liste.",
                details={"operation": "students.list"},
            )
        return data

    def get_student(self, progres_id: str) -> dict:
        """Retourne la fiche validée d'un étudiant."""
        if not progres_id:
            raise IntegrationError("L'identifiant PROGRES est obligatoire.")
        data = self.call(
            "students.get", {"progres_id": progres_id}, method="GET", external_id=progres_id
        )
        return parse_student(data)
