"""M5 - Alertes de seuil d'absences (RG-11 / RG-12).

Seuils par defaut du CDC, reglables par module par N1 (``ModuleAbsencePolicy``)
et globalement via ``settings.ATTENDANCE_THRESHOLDS`` :
  * 5e absence non justifiee **comptee** -> avertissement a l'etudiant ;
  * au-dela (6e)                         -> alerte etudiant + departement/faculte ;
  * 5 absences justifiees                -> alerte departement/faculte.

Les absences en CM et les modules non comptabilises n'alimentent pas le seuil
(``AbsenceCounter.counted_unjustified_count``).

Chaque alerte a une cle de deduplication : un meme seuil ne declenche
qu'une seule alerte par etudiant et par module. Les destinataires
« departement » sont les porteurs N1/N2 du socle P1 dont la portee couvre le
parcours du module.
"""
from __future__ import annotations

from typing import Any, Iterable

from academic_structure.models import Module, TeachingAssignment
from authorization.models import UserRole
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from ..constants import DEFAULT_ABSENCE_THRESHOLD, AlertAudience, AlertLevel, AlertReviewStatus
from ..models import AbsenceCounter, AttendanceAlert
from ..notifications import notify, notify_many
from ..permissions import REVIEW_ROLES, has_scoped_role
from .audit import log
from .policy import policy_for

DEFAULT_THRESHOLDS = {
    "UNJUSTIFIED_WARNING": DEFAULT_ABSENCE_THRESHOLD,
    "UNJUSTIFIED_ALERT": DEFAULT_ABSENCE_THRESHOLD + 1,
    "JUSTIFIED_ALERT": 5,
    "MAX_UNJUSTIFIED": DEFAULT_ABSENCE_THRESHOLD + 1,
    "MAX_JUSTIFIED": 5,
    "MAX_ABSENCES": DEFAULT_ABSENCE_THRESHOLD + 1,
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
    """Cree les alertes dont le seuil est atteint (sans doublon).

    RG-12 : avertissement a la Nieme absence comptee, alerte au-dela. Le seuil
    vient du reglage N1 du module ; ``UNJUSTIFIED_ALERT`` ne peut etre force
    globalement que via ``settings.ATTENDANCE_THRESHOLDS``.
    """
    limits = thresholds()
    created: list[AttendanceAlert] = []

    policy = policy_for(counter.module_id)
    if not policy.counts_toward_threshold:
        return created

    counted = counter.counted_unjustified_count
    warning = policy.threshold
    configured = getattr(settings, "ATTENDANCE_THRESHOLDS", None) or {}
    if isinstance(configured, dict) and "UNJUSTIFIED_ALERT" in configured:
        alert_level = limits["UNJUSTIFIED_ALERT"]
    else:
        alert_level = warning + 1
    justified_level = limits["JUSTIFIED_ALERT"]

    if counted >= warning:
        item = _alert(
            counter,
            level=AlertLevel.UNJUSTIFIED_WARNING,
            audience=AlertAudience.STUDENT,
            count=counted,
            threshold=warning,
            max_value=alert_level,
            kind="unjustified",
        )
        if item:
            created.append(item)

    if counted > warning and counted >= alert_level:
        for audience in (AlertAudience.STUDENT, AlertAudience.DEPARTMENT):
            item = _alert(
                counter,
                level=AlertLevel.UNJUSTIFIED_ALERT,
                audience=audience,
                count=counted,
                threshold=alert_level,
                max_value=alert_level,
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


def decide_alert(
    *,
    reviewer,
    alert_id: int,
    action: str,
    reason: str = "",
    request=None,
    now=None,
) -> AttendanceAlert:
    """Decision N1 sur une alerte de seuil / element de rapport."""
    normalized = str(action or "").strip().upper()
    if normalized in ("APPROVE", "APPROVED", "APPROUVER", "ACCEPT", "ACCEPTED", "ACCEPTER"):
        target_status = AlertReviewStatus.APPROVED
    elif normalized in ("REJECT", "REJECTED", "REJETER"):
        target_status = AlertReviewStatus.REJECTED
    else:
        raise ValidationError({"action": ["Valeur attendue : APPROVE ou REJECT."]})

    reason = (reason or "").strip()
    if target_status == AlertReviewStatus.REJECTED and not reason:
        raise ValidationError({"reason": ["Le motif de rejet est obligatoire."]})

    with transaction.atomic():
        alert = (
            AttendanceAlert.objects.select_for_update(of=("self",))
            .select_related(
                "student",
                "module",
                "module__teaching_unit__program__department__faculty",
            )
            .filter(pk=alert_id)
            .first()
        )
        if alert is None:
            raise NotFound("Alerte de presence introuvable.")

        program = alert.module.teaching_unit.program
        if not has_scoped_role(reviewer, REVIEW_ROLES, program):
            raise PermissionDenied(
                "Seul le chef de departement (N1) du parcours peut statuer sur cette alerte."
            )
        if alert.review_status != AlertReviewStatus.PENDING:
            raise ValidationError(
                {"detail": "Cette alerte a deja ete traitee."},
                code="ALERT_ALREADY_DECIDED",
            )

        moment = now or timezone.now()
        alert.review_status = target_status
        alert.reviewed_by = reviewer
        alert.reviewed_at = moment
        alert.review_reason = reason if target_status == AlertReviewStatus.REJECTED else reason
        alert.save(
            update_fields=["review_status", "reviewed_by", "reviewed_at", "review_reason"]
        )

    module_label = alert.module_label or alert.module_id
    if target_status == AlertReviewStatus.APPROVED:
        msg = f"L'alerte de seuil sur le module {module_label} a ete approuvee par le departement (N1)."
        level = "info"
    else:
        msg = (
            f"L'alerte de seuil sur le module {module_label} a ete rejetee par le departement (N1). "
            f"Motif : {reason}"
        )
        level = "warning"

    notify(
        alert.student,
        "Decision sur alerte d'assiduite",
        msg,
        data={"module_id": alert.module_id, "review_status": target_status},
        level=level,
        target_id=alert.module_id,
    )
    teacher_ids = list(
        TeachingAssignment.objects.filter(module_id=alert.module_id).values_list(
            "teacher_id", flat=True
        )
    )
    if teacher_ids:
        teachers = list(
            get_user_model().objects.filter(pk__in=teacher_ids, is_active=True)
        )
        notify_many(
            teachers,
            "Decision sur alerte d'assiduite",
            msg,
            data={"module_id": alert.module_id, "review_status": target_status},
            level=level,
            target_id=alert.module_id,
        )

    log(
        reviewer,
        "ALERT_DECIDED",
        target=alert,
        request=request,
        decision=target_status,
        reason=reason,
    )
    return alert
