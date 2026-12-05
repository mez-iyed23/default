"""Ressource pédagogique : le support déposé pour un module."""

from django.conf import settings
from django.db import models
from django.utils import timezone

from academic_structure.models import Module

from organization.models import ResourceCategory, TimeStampedModel


class Resource(TimeStampedModel):
    """Fiche descriptive d'une ressource ; le fichier vit dans ses versions."""

    titre = models.CharField("titre", max_length=255)
    description = models.TextField("description", blank=True)
    module = models.ForeignKey(
        Module,
        on_delete=models.PROTECT,
        related_name="resources",
        verbose_name="module",
    )
    categorie = models.ForeignKey(
        ResourceCategory,
        on_delete=models.PROTECT,
        related_name="resources",
        verbose_name="catégorie",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="resources_uploaded",
        verbose_name="déposée par",
    )
    est_epingle = models.BooleanField(
        "épinglée",
        default=False,
        help_text="Les ressources épinglées apparaissent en tête de liste.",
    )
    disponible_a_partir_de = models.DateTimeField(
        "disponible à partir du",
        null=True,
        blank=True,
        default=None,
        help_text=(
            "Vide : visible immédiatement. Sinon, publication planifiée à cette date."
        ),
    )

    class Meta:
        # Les ressources épinglées d'abord, puis les plus récentes.
        ordering = ("-est_epingle", "-created_at")
        verbose_name = "ressource"
        verbose_name_plural = "ressources"

    def __str__(self):
        return self.titre

    @property
    def version_actuelle(self):
        """Dernière version déposée (la plus récente), sans écraser les autres."""
        prechargees = getattr(self, "_prefetched_objects_cache", {}).get("versions")
        if prechargees is not None:
            return max(prechargees, key=lambda version: version.version_number, default=None)
        return self.versions.order_by("-version_number").first()

    @property
    def nombre_versions(self) -> int:
        return self.versions.count()

    @property
    def est_publie(self) -> bool:
        """Vrai dès que la ressource est visible (publication immédiate ou passée)."""
        return (
            self.disponible_a_partir_de is None
            or self.disponible_a_partir_de <= timezone.now()
        )
