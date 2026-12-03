"""Rôles (RBAC), groupes de module et inscriptions des étudiants (R-03)."""

from django.conf import settings
from django.db import models

from organization.models import TimeStampedModel


class Role(models.TextChoices):
    ETUDIANT = "A1", "Étudiant"
    ENSEIGNANT = "A2", "Enseignant"


class UserRole(TimeStampedModel):
    """Rôle attribué à un compte : A1 (étudiant) ou A2 (enseignant)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="role_assignments",
        verbose_name="utilisateur",
    )
    role = models.CharField("rôle", max_length=2, choices=Role.choices)

    class Meta:
        ordering = ("user_id", "role")
        constraints = [
            models.UniqueConstraint(fields=("user", "role"), name="unique_role_par_utilisateur")
        ]
        verbose_name = "rôle utilisateur"
        verbose_name_plural = "rôles utilisateurs"

    def __str__(self):
        return f"{self.user} — {self.get_role_display()}"


class ModuleGroup(TimeStampedModel):
    """Groupe d'étudiants rattaché à un module (groupe 1, groupe 2...)."""

    module = models.ForeignKey(
        "organization.Module",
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
    """Inscription d'un étudiant à un groupe : condition d'accès aux ressources."""

    etudiant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name="étudiant",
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
