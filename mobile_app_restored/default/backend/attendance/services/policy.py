"""RG-11 / RG-12 : comptage des absences par module, reglable par N1.

Par defaut (aucune ligne ``ModuleAbsencePolicy``) :
  * le module alimente le seuil d'absences ;
  * les absences en CM ne comptent pas ;
  * le seuil vaut 5 (avertissement a la 5e absence comptee, alerte au-dela).

Le reglage est stocke dans le module presences : aucune migration du socle P1
n'est necessaire et P3 ne depend toujours pas de M1.
"""
from __future__ import annotations

from dataclasses import dataclass

from academic_structure.models import Module
from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from ..constants import DEFAULT_ABSENCE_THRESHOLD, SessionType
from ..models import ModuleAbsencePolicy
from ..permissions import REVIEW_ROLES, has_scoped_role
from .audit import log


def default_threshold() -> int:
    """Seuil par defaut, reglable globalement via ``ATTENDANCE_THRESHOLDS``."""
    configured = getattr(settings, "ATTENDANCE_THRESHOLDS", None) or {}
    try:
        return max(1, int(configured.get("UNJUSTIFIED_WARNING", DEFAULT_ABSENCE_THRESHOLD)))
    except (TypeError, ValueError):
        return DEFAULT_ABSENCE_THRESHOLD


@dataclass(frozen=True)
class AbsencePolicy:
    """Reglage effectif d'un module (ligne explicite ou valeurs par defaut)."""

    counts_toward_threshold: bool = True
    cm_counted: bool = False
    threshold: int = DEFAULT_ABSENCE_THRESHOLD
    customized: bool = False

    def counts(self, session_type: str | None) -> bool:
        if not self.counts_toward_threshold:
            return False
        if (session_type or "") == SessionType.CM and not self.cm_counted:
            return False
        return True

    def as_dict(self) -> dict:
        return {
            "counts_toward_threshold": self.counts_toward_threshold,
            "cm_counted": self.cm_counted,
            "threshold": self.threshold,
            "customized": self.customized,
        }


def policy_for(module_id: int) -> AbsencePolicy:
    row = ModuleAbsencePolicy.objects.filter(module_id=module_id).first()
    if row is None:
        return AbsencePolicy(threshold=default_threshold())
    return AbsencePolicy(
        counts_toward_threshold=row.counts_toward_threshold,
        cm_counted=row.cm_counted,
        threshold=row.threshold,
        customized=True,
    )


def policies_for(module_ids) -> dict[int, AbsencePolicy]:
    """Reglages de plusieurs modules en une requete (evite le N+1)."""
    ids = sorted({int(pk) for pk in module_ids if pk is not None})
    fallback = AbsencePolicy(threshold=default_threshold())
    result = {pk: fallback for pk in ids}
    for row in ModuleAbsencePolicy.objects.filter(module_id__in=ids):
        result[row.module_id] = AbsencePolicy(
            counts_toward_threshold=row.counts_toward_threshold,
            cm_counted=row.cm_counted,
            threshold=row.threshold,
            customized=True,
        )
    return result


def set_policy(
    actor,
    module_id: int,
    *,
    counts_toward_threshold: bool | None = None,
    cm_counted: bool | None = None,
    threshold: int | None = None,
    request=None,
) -> ModuleAbsencePolicy:
    """Cree / met a jour le reglage N1 d'un module puis recalcule les compteurs."""
    from . import alerts, counters

    module = (
        Module.objects.select_related("teaching_unit__program__department__faculty")
        .filter(pk=module_id)
        .first()
    )
    if module is None:
        raise NotFound("Module introuvable.")
    program = module.teaching_unit.program
    if not has_scoped_role(actor, REVIEW_ROLES, program):
        raise PermissionDenied(
            "Seul le chef de departement (N1) du parcours peut regler le comptage des absences."
        )

    current = policy_for(module_id)
    new_counts = (
        current.counts_toward_threshold
        if counts_toward_threshold is None
        else bool(counts_toward_threshold)
    )
    new_cm = current.cm_counted if cm_counted is None else bool(cm_counted)
    if threshold is None:
        new_threshold = current.threshold
    else:
        try:
            new_threshold = int(threshold)
        except (TypeError, ValueError):
            raise ValidationError({"threshold": ["Valeur entiere attendue."]})
        if new_threshold < 1:
            raise ValidationError({"threshold": ["Le seuil doit etre superieur ou egal a 1."]})

    with transaction.atomic():
        row, _ = ModuleAbsencePolicy.objects.update_or_create(
            module=module,
            defaults={
                "counts_toward_threshold": new_counts,
                "cm_counted": new_cm,
                "threshold": new_threshold,
                "updated_by": actor if getattr(actor, "is_authenticated", False) else None,
            },
        )
        recalculated = counters.recalculate_module(module_id)
        alerts.evaluate_many(recalculated)

    log(
        actor,
        "ABSENCE_POLICY_UPDATED",
        target=row,
        request=request,
        module_id=module_id,
        counts_toward_threshold=new_counts,
        cm_counted=new_cm,
        threshold=new_threshold,
    )
    return row