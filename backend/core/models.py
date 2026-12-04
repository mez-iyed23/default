"""Modèles abstraits réutilisables."""

from __future__ import annotations

from django.db import models


class TimeStampedModel(models.Model):
    """Ajoute des horodatages de création et de mise à jour.

    ``created_at`` est indexé car il sert très souvent de critère de tri ou de
    filtre (listes paginées, journaux, notifications).
    """

    created_at = models.DateTimeField(
        "créé le", auto_now_add=True, db_index=True
    )
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        abstract = True
        get_latest_by = "created_at"
