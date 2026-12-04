"""Groupes de module et inscriptions des etudiants (R-03).

Le module reference est celui du socle P1 (``academic_structure.Module``) : il
n'existe plus de table « module » propre au depot de ressources. Les roles ne
sont pas stockes ici non plus : ils appartiennent a ``authorization`` (P1).
"""

from django.conf import settings
from django.db import models

from organization.models import TimeStampedModel


class ModuleGroup(TimeStampedModel):
    """Groupe d'etudiants rattache a un module (groupe 1, groupe 2...)."""

    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.CASCADE,
        related_name="groups",
        verbose_name="module",
    )
    nom = models.CharField("nom", max_length=50)

    class Meta:
        ordering = ("module_id", "nom")
        constraints = [
            models.UniqueConstraint(fields=("module", "nom"), name="unique_groupe_par_module")
        ]
        verbose_name = "groupe de module"
        verbose_name_plural = "groupes de module"

    def __str__(self):
        return f"{self.module.code} — {self.nom}"


class Enrollment(TimeStampedModel):
    """Inscription d'un etudiant a un groupe : condition d'acces aux ressources."""

    etudiant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="module_enrollments",
        verbose_name="etudiant",
    )
    groupe = models.ForeignKey(
        ModuleGroup,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="groupe",
    )

    class Meta:
        ordering = ("groupe_id", "etudiant_id")
        constraints = [
            models.UniqueConstraint(
                fields=("etudiant", "groupe"), name="unique_inscription_par_groupe"
            )
        ]
        verbose_name = "inscription"
        verbose_name_plural = "inscriptions"

    def __str__(self):
        return f"{self.etudiant} → {self.groupe}"
