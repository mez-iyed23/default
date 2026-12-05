"""Modèles propres au portail mobile.

Une seule entité est stockée ici : les notes de module. Elles sont alimentées
par l'administration (admin Django / import) et l'API mobile ne les expose
qu'en **lecture seule** : aucune route d'écriture n'est montée, une note ne
peut donc jamais être créée ni modifiée depuis l'application.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

__all__ = ["StudentGrade"]


class StudentGrade(TimeStampedModel):
    """Notes TD / TP / Examen d'un étudiant pour un module."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="module_grades",
        verbose_name="étudiant",
    )
    module = models.ForeignKey(
        "academic_structure.Module",
        on_delete=models.CASCADE,
        related_name="student_grades",
        verbose_name="module",
    )
    td = models.DecimalField(
        "note TD", max_digits=4, decimal_places=2, null=True, blank=True
    )
    tp = models.DecimalField(
        "note TP", max_digits=4, decimal_places=2, null=True, blank=True
    )
    exam = models.DecimalField(
        "note examen", max_digits=4, decimal_places=2, null=True, blank=True
    )

    class Meta:
        verbose_name = "note de module"
        verbose_name_plural = "notes de module"
        ordering = ("module__code",)
        constraints = [
            models.UniqueConstraint(
                fields=["student", "module"], name="uniq_grade_per_student_module"
            )
        ]

    def __str__(self) -> str:
        return f"{self.student_id}/{self.module_id}"

    @property
    def moyenne(self) -> float | None:
        """Moyenne des notes renseignées (aucune note = pas de moyenne)."""
        values = [value for value in (self.td, self.tp, self.exam) if value is not None]
        if not values:
            return None
        total = sum((Decimal(str(value)) for value in values), Decimal("0"))
        return float((total / Decimal(len(values))).quantize(Decimal("0.01")))
