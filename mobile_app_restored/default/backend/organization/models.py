"""Taxonomie des ressources pedagogiques (M3).

Les modules, parcours, niveaux et semestres ne sont **pas** definis ici : ils
appartiennent au socle P1 (``academic_structure``). Ce module ne porte que la
categorie d'une ressource, referentiel propre au depot pedagogique.
"""

from django.db import models


class TimeStampedModel(models.Model):
    """Base abstraite fournissant les horodatages de creation et de mise a jour."""

    created_at = models.DateTimeField("creee le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiee le", auto_now=True)

    class Meta:
        abstract = True


class ResourceCategory(TimeStampedModel):
    """Categorie d'une ressource : Cours, TD, TP, Annales ou Bibliographies."""

    class Code(models.TextChoices):
        COURS = "COURS", "Cours"
        TD = "TD", "TD"
        TP = "TP", "TP"
        ANNALES = "ANNALES", "Annales"
        BIBLIOGRAPHIES = "BIBLIOGRAPHIES", "Bibliographies"

    code = models.CharField("code", max_length=20, choices=Code.choices, unique=True)
    nom = models.CharField("nom", max_length=50)
    description = models.TextField("description", blank=True)

    class Meta:
        ordering = ("code",)
        verbose_name = "categorie de ressource"
        verbose_name_plural = "categories de ressources"

    def __str__(self):
        return self.nom
