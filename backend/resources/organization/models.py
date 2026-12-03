"""Taxonomie pédagogique : Spécialité, Niveau, Module et catégories de ressources."""

from django.db import models


class TimeStampedModel(models.Model):
    """Base abstraite fournissant les horodatages de création et de mise à jour."""

    created_at = models.DateTimeField("créée le", auto_now_add=True)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        abstract = True


class Specialite(TimeStampedModel):
    """Spécialité (filière) à laquelle appartiennent les niveaux."""

    code = models.CharField("code", max_length=20, unique=True)
    nom = models.CharField("nom", max_length=150)
    description = models.TextField("description", blank=True)

    class Meta:
        ordering = ("nom",)
        verbose_name = "spécialité"
        verbose_name_plural = "spécialités"

    def __str__(self):
        return f"{self.code} — {self.nom}"


class Niveau(TimeStampedModel):
    """Niveau d'études (L1, L2, L3, M1, M2...) rattaché à une spécialité."""

    specialite = models.ForeignKey(
        Specialite,
        on_delete=models.PROTECT,
        related_name="niveaux",
        verbose_name="spécialité",
    )
    code = models.CharField("code", max_length=20)
    nom = models.CharField("nom", max_length=150, blank=True)

    class Meta:
        ordering = ("specialite__nom", "code")
        constraints = [
            models.UniqueConstraint(
                fields=("specialite", "code"),
                name="unique_niveau_par_specialite",
            )
        ]
        verbose_name = "niveau"
        verbose_name_plural = "niveaux"

    def __str__(self):
        return f"{self.specialite.code} {self.code}"


class Module(TimeStampedModel):
    """Module enseigné dans un niveau ; il porte les groupes et les ressources."""

    niveau = models.ForeignKey(
        Niveau,
        on_delete=models.PROTECT,
        related_name="modules",
        verbose_name="niveau",
    )
    code = models.CharField("code", max_length=30)
    nom = models.CharField("nom", max_length=200)
    description = models.TextField("description", blank=True)

    class Meta:
        ordering = ("code",)
        constraints = [
            models.UniqueConstraint(
                fields=("niveau", "code"),
                name="unique_module_par_niveau",
            )
        ]
        verbose_name = "module"
        verbose_name_plural = "modules"

    def __str__(self):
        return f"{self.code} — {self.nom}"


class ResourceCategory(TimeStampedModel):
    """Catégorie d'une ressource : Cours, TD, TP, Annales ou Bibliographies."""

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
        verbose_name = "catégorie de ressource"
        verbose_name_plural = "catégories de ressources"

    def __str__(self):
        return self.nom
