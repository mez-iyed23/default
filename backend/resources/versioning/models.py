"""Historique de versions non destructif (R-04)."""

import os

from django.conf import settings
from django.db import models

from uploads.models import Resource


def chemin_version(instance, filename: str) -> str:
    """Chaque version possède son propre dossier : aucun fichier n'en écrase un autre."""
    nom = os.path.basename(filename)
    numero = instance.version_number or "nouvelle"
    return f"resources/{instance.resource_id}/v{numero}/{nom}"


class ResourceVersion(models.Model):
    """Version figée d'une ressource : v1, v2, v3... jamais réécrite."""

    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name="versions",
        verbose_name="ressource",
    )
    version_number = models.PositiveIntegerField("numéro de version")
    fichier = models.FileField("fichier", upload_to=chemin_version, max_length=255)
    nom_original = models.CharField("nom d'origine", max_length=255)
    taille = models.PositiveBigIntegerField("taille (octets)")
    extension = models.CharField("extension", max_length=10)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="versions_uploaded",
        verbose_name="déposée par",
    )
    note_version = models.CharField(
        "note de version",
        max_length=255,
        blank=True,
        default="",
        help_text="Résumé de ce qui change dans cette version.",
    )
    created_at = models.DateTimeField("déposée le", auto_now_add=True)

    class Meta:
        ordering = ("-version_number",)
        constraints = [
            models.UniqueConstraint(
                fields=("resource", "version_number"),
                name="unique_version_number_par_ressource",
            )
        ]
        verbose_name = "version de ressource"
        verbose_name_plural = "versions de ressource"

    def __str__(self):
        return f"{self.resource.titre} — v{self.version_number}"

    @classmethod
    def prochain_numero(cls, resource_id: int) -> int:
        dernier = cls.objects.filter(resource_id=resource_id).aggregate(
            models.Max("version_number")
        )["version_number__max"]
        return (dernier or 0) + 1

    def save(self, *args, **kwargs):
        if not self.version_number:
            self.version_number = self.prochain_numero(self.resource_id)
        if not self.nom_original:
            self.nom_original = os.path.basename(self.fichier.name or "")
        super().save(*args, **kwargs)


class ResourceConsultation(models.Model):
    """Événement de consultation : un téléchargement autorisé d'une version (R-05)."""

    resource = models.ForeignKey(
        Resource,
        on_delete=models.CASCADE,
        related_name="consultations",
        verbose_name="ressource",
    )
    version = models.ForeignKey(
        ResourceVersion,
        on_delete=models.CASCADE,
        related_name="consultations",
        verbose_name="version",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consultations",
        verbose_name="utilisateur",
    )
    consulted_at = models.DateTimeField("consultée le", auto_now_add=True)

    class Meta:
        ordering = ("-consulted_at",)
        indexes = [
            models.Index(fields=("resource", "user"), name="consultation_ressource_user"),
        ]
        verbose_name = "consultation de ressource"
        verbose_name_plural = "consultations de ressource"

    def __str__(self):
        return f"{self.resource} v{self.version.version_number} — {self.user}"
