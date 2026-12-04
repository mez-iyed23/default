"""Rôles et attributions de rôles.

Rôles du projet (aucun N4) :

====  ==========================  =====================================
Code  Libellé                     Portée
====  ==========================  =====================================
A1    Étudiant                    Ses propres données
A2    Enseignant                  Ses modules
A3    Appui technique (ATS)       Support
N1    Département                 Un département
N2    Faculté                     Une faculté
N3    Rectorat                    Établissement (autorité suprême)
====  ==========================  =====================================

Un rôle est **distinct de la portée** : être N1 ne donne pas accès à tous les
départements, seulement à celui (ou ceux) rattachés à l'attribution.
"""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from core.models import TimeStampedModel

__all__ = ["Role", "UserRole"]


class Role(TimeStampedModel):
    """Rôle fonctionnel (référentiel quasi statique)."""

    class Code(models.TextChoices):
        A1 = "A1", "A1 — Étudiant"
        A2 = "A2", "A2 — Enseignant"
        A3 = "A3", "A3 — Appui technique (ATS)"
        N1 = "N1", "N1 — Département"
        N2 = "N2", "N2 — Faculté"
        N3 = "N3", "N3 — Rectorat"

    code = models.CharField("code", max_length=4, unique=True, choices=Code.choices)
    label = models.CharField("libellé", max_length=60)
    description = models.TextField("description", blank=True)
    authority_level = models.PositiveSmallIntegerField(
        "niveau d'autorité",
        default=0,
        help_text="Plus la valeur est élevée, plus le rôle est puissant.",
    )
    is_assignable = models.BooleanField(
        "attribuable",
        default=True,
        help_text="Un rôle non attribuable ne peut plus être accordé.",
    )
    permissions = models.ManyToManyField(
        "auth.Permission",
        blank=True,
        related_name="roles",
        verbose_name="permissions Django",
        help_text="Permissions fines associées, en complément du code de rôle.",
    )

    class Meta:
        verbose_name = "rôle"
        verbose_name_plural = "rôles"
        ordering = ["-authority_level", "code"]

    def __str__(self) -> str:
        return self.label or self.code

    @property
    def is_top_authority(self) -> bool:
        return self.code == self.Code.N3


class UserRole(TimeStampedModel):
    """Attribution d'un rôle à un utilisateur, éventuellement limitée à une portée."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="role_grants",
        verbose_name="utilisateur",
    )
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, related_name="grants", verbose_name="rôle"
    )
    # Portée optionnelle : global (tout nul), faculté, département ou parcours.
    faculty = models.ForeignKey(
        "academic_structure.Faculty",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="role_grants",
        verbose_name="faculté",
    )
    department = models.ForeignKey(
        "academic_structure.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="role_grants",
        verbose_name="département",
    )
    program = models.ForeignKey(
        "academic_structure.Program",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="role_grants",
        verbose_name="parcours",
    )

    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="granted_roles",
        verbose_name="attribué par",
    )
    granted_at = models.DateTimeField("attribué le", default=timezone.now)
    expires_at = models.DateTimeField("expire le", null=True, blank=True)
    is_active = models.BooleanField("actif", default=True)
    reason = models.CharField("motif", max_length=255, blank=True)

    class Meta:
        verbose_name = "attribution de rôle"
        verbose_name_plural = "attributions de rôles"
        ordering = ["-granted_at"]
        constraints = [
            # Une seule attribution globale par (utilisateur, rôle). Les
            # attributions avec portée sont dédupliquées par le service.
            models.UniqueConstraint(
                fields=["user", "role"],
                condition=Q(faculty__isnull=True)
                & Q(department__isnull=True)
                & Q(program__isnull=True),
                name="uniq_global_role_grant",
            ),
            models.CheckConstraint(
                condition=Q(expires_at__isnull=True) | Q(expires_at__gt=F("granted_at")),
                name="role_grant_expires_after_granted",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "is_active"]),
            models.Index(fields=["role", "is_active"]),
        ]

    # -- Validation ---------------------------------------------------------
    def clean(self):
        if self.department_id and self.faculty_id:
            if self.department.faculty_id != self.faculty_id:
                raise DjangoValidationError(
                    {"department": "Le département n'appartient pas à cette faculté."}
                )
        if self.program_id and self.department_id:
            if self.program.department_id != self.department_id:
                raise DjangoValidationError(
                    {"program": "Le parcours n'appartient pas à ce département."}
                )

    # -- Lecture ------------------------------------------------------------
    def is_effective(self, at=None) -> bool:
        """Indique si l'attribution est active à l'instant considéré."""
        if not self.is_active:
            return False
        if self.expires_at is None:
            return True
        return self.expires_at > (at or timezone.now())

    @property
    def scope_type(self) -> str:
        if self.program_id:
            return "program"
        if self.department_id:
            return "department"
        if self.faculty_id:
            return "faculty"
        return "global"

    @property
    def scope_label(self) -> str:
        """Libellé lisible de la portée (jamais utilisé comme identifiant)."""
        if self.program_id:
            return f"parcours:{self.program.code}"
        if self.department_id:
            return f"département:{self.department.code}"
        if self.faculty_id:
            return f"faculté:{self.faculty.code}"
        return "global"

    def __str__(self) -> str:
        state = "" if self.is_active else " (inactif)"
        return f"{self.user.matricule} — {self.role.code} [{self.scope_label}]{state}"
