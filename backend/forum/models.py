"""Fils de discussion et messages du forum par module (R-06)."""

from django.conf import settings
from django.db import models

from access_control.permissions import est_enseignant


class ForumThread(models.Model):
    """Question posée sur un module ; les réponses vivent dans ``reponses``."""

    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.CASCADE,
        related_name="forum_threads",
        verbose_name="module",
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="forum_threads",
        verbose_name="auteur",
    )
    titre = models.CharField("titre", max_length=255)
    contenu = models.TextField("contenu")
    est_resolu = models.BooleanField("résolu", default=False)
    created_at = models.DateTimeField("créée le", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "fil de discussion"
        verbose_name_plural = "fils de discussion"

    def __str__(self):
        return self.titre


class ForumMessage(models.Model):
    """Réponse à un fil ; le drapeau enseignant est posé automatiquement (R-06)."""

    thread = models.ForeignKey(
        ForumThread,
        on_delete=models.CASCADE,
        related_name="reponses",
        verbose_name="fil de discussion",
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="forum_messages",
        verbose_name="auteur",
    )
    contenu = models.TextField("contenu")
    est_reponse_enseignant = models.BooleanField("réponse d'enseignant", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        verbose_name = "message de forum"
        verbose_name_plural = "messages de forum"

    def __str__(self):
        return f"{self.thread} — {self.auteur}"

    def save(self, *args, **kwargs):
        if self.auteur_id:
            self.est_reponse_enseignant = est_enseignant(self.auteur)
        super().save(*args, **kwargs)
