"""M5 - Alertes de seuil d'absences.

Seuils par defaut du projet (configurables via settings.ATTENDANCE_THRESHOLDS) :
  * 2 absences non justifiees  -> avertissement a l'etudiant ;
  * 3 absences non justifiees  -> alerte etudiant + departement/faculte ;
  * 5 absences justifiees      -> alerte departement/faculte.

Chaque alerte a une cle de deduplication : un meme seuil ne declenche
qu'une seule alerte par etudiant et par module. Les destinataires
« departement » sont les porteurs N1/N2 du socle P1 dont la portee couvre le
parcours du module.
"""
from __future__ import annotations

from typing import Any, Iterable

from academic_structure.models import Module
from authorization.models import UserRole
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from ..constants import AlertAudience, AlertLevel
from ..models import AbsenceCounter, AttendanceAlert
from ..notifications import notify, notify_many

DEFAULT_THRESHOLDS = {
    "UNJUSTIFIED_WARNING": 2,
    "UNJUSTIFIED_ALERT": 3,
    "JUSTIFIED_ALERT": 5,
    "MAX_UNJUSTIFIED": 3,
    "MAX_JUSTIFIED": 5,
    "MAX_ABSENCES": 3,
}


def thresholds() -> dict[str, int]:
    configured = getattr(settings, "ATTENDANCE_THRESHOLDS", None) or {}
    merged = dict(DEFAULT_THRESHOLDS)
    if isinstance(configured, dict):
        for key, value in configured.items():
            if key in merged:
                try:
                    merged[key] = int(value)
                except (TypeError, ValueError):
                    continue
    return merged


def department_recipients(module: Module) -> list[Any]:
    """Porteurs N1/N2 dont la portee couvre le parcours du module."""
    program = module.teaching_unit.program
    department = program.department
    now = timezone.now()
    grants = (
        UserRole.objects.filter(is_active=True, role__code__in=("N1", "N2"))
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
        .filter(
            Q(faculty__isnull=True, department__isnull=True, program__isnull=True)
            | Q(department=department)
            | Q(faculty=department.faculty)
            | Q(program=program)
        )
    )
    user_ids = list(grants.values_list("user_id", flat=True).distinct())
    return list(get_user_model().objects.filter(pk__in=user_ids, is_active=True))


def _alert(
    counter: AbsenceCounter,
    *,
    level: str,
    audience: str,
    count: int,
    threshold: int,
    max_value: int,
    kind: str,
) -> AttendanceAlert | None:
    key = f"{counter.student_id}:{counter.module_id}:{level}:{threshold}:{audience}"
    module = counter.module_label or str(counter.module_id)
    if kind == "unjustified":
        message = (
            f"{count} absence(s) non justifiee(s) sur {counter.total_sessions} seance(s) "
            f"pour le module {module} (seuil {threshold}/{max_value})."
        )
    else:
        message = (
            f"{count} absence(s) justifiee(s) sur {counter.total_sessions} seance(s) "
            f"pour le module {module} (seuil {threshold}/{max_value})."
        )
    alert, created = AttendanceAlert.objects.get_or_create(
        dedupe_key=key,
        defaults={
            "student_id": counter.student_id,
            "module_id": counter.module_id,
            "level": level,
            "audience": audience,
            "unjustified_count": counter.unjustified_count,
            "justified_count": counter.justified_count,
            "threshold_value": threshold,
            "message": message,
        },
    )
    if not created:
        return None

    data = {
        "level": level,
        "module_id": counter.module_id,
        "unjustified": counter.unjustified_count,
        "justified": counter.justified_count,
    }
    if audience == AlertAudience.STUDENT:
        reference = notify(
            counter.student,
            "Alerte de presence",
            message,
            data=data,
            level="warning",
            target_id=counter.module_id,
        )
        if reference:
            alert.notification_reference = reference[:100]
            alert.delivered = True
            alert.save(update_fields=["notification_reference", "delivered"])
    else:
        references = notify_many(
            department_recipients(counter.module),
            "Alerte de presence",
            message,
            data=data,
            level="warning",
            target_id=counter.module_id,
        )
        if references:
            alert.notification_reference = ",".join(references)[:100]
            alert.delivered = True
            alert.save(update_fields=["notification_reference", "delivered"])
    return alert


def evaluate(counter: AbsenceCounter) -> list[AttendanceAlert]:
    """Cree les alertes dont le seuil est atteint (sans doublon)."""
    limits = thresholds()
    created: list[AttendanceAlert] = []

    warning = limits["UNJUSTIFIED_WARNING"]
    alert_level = limits["UNJUSTIFIED_ALERT"]
    justified_level = limits["JUSTIFIED_ALERT"]

    if counter.unjustified_count >= warning:
        item = _alert(
            counter,
            level=AlertLevel.UNJUSTIFIED_WARNING,
            audience=AlertAudience.STUDENT,
            count=counter.unjustified_count,
            threshold=warning,
            max_value=limits["MAX_UNJUSTIFIED"],
            kind="unjustified",
        )
        if item:
            created.append(item)

    if counter.unjustified_count >= alert_level:
        for audience in (AlertAudience.STUDENT, AlertAudience.DEPARTMENT):
            item = _alert(
                counter,
                level=AlertLevel.UNJUSTIFIED_ALERT,
                audience=audience,
                count=counter.unjustified_count,
                threshold=alert_level,
                max_value=limits["MAX_UNJUSTIFIED"],
                kind="unjustified",
            )
            if item:
                created.append(item)

    if counter.justified_count >= justified_level:
        item = _alert(
            counter,
            level=AlertLevel.JUSTIFIED_ALERT,
            audience=AlertAudience.DEPARTMENT,
            count=counter.justified_count,
            threshold=justified_level,
            max_value=limits["MAX_JUSTIFIED"],
            kind="justified",
        )
        if item:
            created.append(item)

    return created


def evaluate_many(counters: Iterable[AbsenceCounter]) -> list[AttendanceAlert]:
    created: list[AttendanceAlert] = []
    for counter in counters:
        created.extend(evaluate(counter))
    return created


def alerts_for_student(student_id: int) -> list[AttendanceAlert]:
    return list(AttendanceAlert.objects.filter(student_id=student_id))
