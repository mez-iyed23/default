"""B1 - Rapports de presence par etudiant / groupe / module / seance / periode."""
from __future__ import annotations

import csv
import io
from decimal import ROUND_HALF_UP, Decimal

from academic_structure.models import Module, Program
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from ..constants import AttendanceStatus, JustificationStatus, Role
from ..models import AttendanceAlert, AttendanceRecord, ExclusionCase, Justification
from ..permissions import (
    can_read_reports,
    display_name,
    has_role,
    scope_program_ids,
    teacher_allowed_scope,
)
from .pdf import build as build_pdf


def _empty_row(student_id: int, matricule: str, name: str) -> dict:
    return {
        "student_id": student_id,
        "matricule": matricule,
        "name": name,
        "total_sessions": 0,
        "present": 0,
        "absent": 0,
        "justified": 0,
        "unjustified": 0,
        "pending": 0,
        "attendance_rate": 0.0,
        "justifications": {
            JustificationStatus.PENDING: 0,
            JustificationStatus.ACCEPTED: 0,
            JustificationStatus.REJECTED: 0,
        },
    }


def build_report(
    *,
    user,
    student_id: int | None = None,
    group_id: int | None = None,
    module_id: int | None = None,
    timetable_session_id: int | None = None,
    attendance_session_id: int | None = None,
    date_from=None,
    date_to=None,
) -> dict:
    if not can_read_reports(user):
        raise PermissionDenied("Acces refuse : vous n'avez pas acces aux rapports de presence.")

    queryset = AttendanceRecord.objects.select_related(
        "attendance_session",
        "attendance_session__module",
        "attendance_session__program",
        "justification",
        "student",
    ).order_by("attendance_session__session_date", "student_name", "matricule")

    #: ``None`` = portee globale (N3 / superutilisateur).
    program_ids: set[int] | None = None
    allowed_teacher_modules: set[int] | None = None
    is_staff = bool(getattr(user, "is_superuser", False)) or has_role(
        user, Role.N1, Role.N2, Role.N3
    )

    if is_staff:
        program_ids = scope_program_ids(user)
        if program_ids is not None:
            if group_id is not None and group_id not in program_ids:
                raise PermissionDenied(
                    "Acces refuse : ce groupe est hors de votre perimetre."
                )
            if module_id is not None:
                mod = (
                    Module.objects.select_related("teaching_unit")
                    .filter(pk=module_id)
                    .first()
                )
                if mod is not None and mod.teaching_unit.program_id not in program_ids:
                    raise PermissionDenied(
                        "Acces refuse : ce module est hors de votre perimetre."
                    )
            queryset = queryset.filter(attendance_session__program_id__in=program_ids)
    elif has_role(user, Role.TEACHER):
        allowed_teacher_modules, allowed_teacher_programs = teacher_allowed_scope(user)
        if module_id is not None and module_id not in allowed_teacher_modules:
            raise PermissionDenied(
                "Acces refuse : vous ne pouvez consulter que les rapports de vos propres modules."
            )
        if group_id is not None and group_id not in allowed_teacher_programs:
            raise PermissionDenied(
                "Acces refuse : vous ne pouvez consulter que les rapports de vos propres groupes."
            )
        queryset = queryset.filter(
            attendance_session__teacher_id=getattr(user, "pk", None)
        )
    else:  # pragma: no cover - couvert par can_read_reports
        raise PermissionDenied("Acces refuse : vous n'avez pas acces aux rapports de presence.")

    if attendance_session_id:
        queryset = queryset.filter(attendance_session_id=attendance_session_id)
    if timetable_session_id:
        queryset = queryset.filter(
            attendance_session__timetable_session_id=timetable_session_id
        )
    if student_id:
        queryset = queryset.filter(student_id=student_id)
    # "groupe" = parcours + niveau de l'inscription P1.
    if group_id:
        queryset = queryset.filter(attendance_session__program_id=group_id)
    if module_id:
        queryset = queryset.filter(attendance_session__module_id=module_id)
    if date_from:
        queryset = queryset.filter(attendance_session__session_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(attendance_session__session_date__lte=date_to)

    rows: dict[int, dict] = {}
    for record in queryset:
        row = rows.setdefault(
            record.student_id,
            _empty_row(
                record.student_id,
                record.matricule,
                record.student_name or display_name(record.student),
            ),
        )
        row["total_sessions"] += 1
        if record.status == AttendanceStatus.PRESENT:
            row["present"] += 1
            continue

        row["absent"] += 1
        justification = getattr(record, "justification", None)
        if justification is None:
            row["unjustified"] += 1
        elif justification.status == JustificationStatus.ACCEPTED:
            row["justified"] += 1
            row["justifications"][JustificationStatus.ACCEPTED] += 1
        elif justification.status == JustificationStatus.PENDING:
            row["pending"] += 1
            row["justifications"][JustificationStatus.PENDING] += 1
        else:
            row["unjustified"] += 1
            row["justifications"][JustificationStatus.REJECTED] += 1

    for row in rows.values():
        if row["total_sessions"]:
            row["attendance_rate"] = float(
                (
                    Decimal(row["present"]) * Decimal(100) / Decimal(row["total_sessions"])
                ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            )

    totals = {
        "students": len(rows),
        "sessions": 0,
        "present": 0,
        "absent": 0,
        "justified": 0,
        "unjustified": 0,
        "pending": 0,
        "attendance_rate": 0.0,
    }
    for row in rows.values():
        totals["sessions"] += row["total_sessions"]
        totals["present"] += row["present"]
        totals["absent"] += row["absent"]
        totals["justified"] += row["justified"]
        totals["unjustified"] += row["unjustified"]
        totals["pending"] += row["pending"]
    if totals["present"] + totals["absent"]:
        totals["attendance_rate"] = float(
            (
                Decimal(totals["present"])
                * Decimal(100)
                / Decimal(totals["present"] + totals["absent"])
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )

    student_ids = list(rows.keys())
    alert_queryset = AttendanceAlert.objects.filter(
        student_id__in=student_ids
    ).select_related("student", "module", "reviewed_by")
    case_queryset = ExclusionCase.objects.filter(student_id__in=student_ids)
    justification_queryset = Justification.objects.filter(
        student_id__in=student_ids
    ).select_related(
        "student",
        "decided_by",
        "record__attendance_session__module",
        "record__attendance_session__program",
    )

    if module_id:
        alert_queryset = alert_queryset.filter(module_id=module_id)
        case_queryset = case_queryset.filter(module_id=module_id)
        justification_queryset = justification_queryset.filter(
            record__attendance_session__module_id=module_id
        )
    if group_id:
        alert_queryset = alert_queryset.filter(module__teaching_unit__program_id=group_id)
        case_queryset = case_queryset.filter(module__teaching_unit__program_id=group_id)
        justification_queryset = justification_queryset.filter(
            record__attendance_session__program_id=group_id
        )
    if program_ids is not None:
        alert_queryset = alert_queryset.filter(
            module__teaching_unit__program_id__in=program_ids
        )
        case_queryset = case_queryset.filter(
            module__teaching_unit__program_id__in=program_ids
        )
        justification_queryset = justification_queryset.filter(
            record__attendance_session__program_id__in=program_ids
        )
    if allowed_teacher_modules is not None:
        alert_queryset = alert_queryset.filter(module_id__in=allowed_teacher_modules)
        case_queryset = case_queryset.filter(module_id__in=allowed_teacher_modules)
        justification_queryset = justification_queryset.filter(
            record__attendance_session__teacher_id=getattr(user, "pk", None)
        )

    alerts = [
        {
            "id": alert.pk,
            "student_id": alert.student_id,
            "student_name": display_name(alert.student),
            "matricule": getattr(alert.student, "matricule", ""),
            "module_id": alert.module_id,
            "module_code": alert.module.code if alert.module_id else "",
            "module_label": alert.module_label,
            "level": alert.level,
            "audience": alert.audience,
            "message": alert.message,
            "review_status": alert.review_status,
            "reviewed_by": alert.reviewed_by_id,
            "reviewed_by_name": display_name(alert.reviewed_by),
            "reviewed_at": alert.reviewed_at.isoformat() if alert.reviewed_at else None,
            "review_reason": alert.review_reason,
            "created_at": alert.created_at.isoformat(),
        }
        for alert in alert_queryset
    ]
    decisions = [
        {
            "id": case.pk,
            "reference": case.reference,
            "student_id": case.student_id,
            "module_id": case.module_id,
            "status": case.status,
            "reason": case.decision_reason or case.reason,
            "decided_at": case.decided_at.isoformat() if case.decided_at else None,
        }
        for case in case_queryset
    ]
    justifications = [
        {
            "id": item.pk,
            "student_id": item.student_id,
            "student_name": display_name(item.student),
            "matricule": getattr(item.student, "matricule", ""),
            "module_id": item.record.attendance_session.module_id,
            "module_label": item.record.attendance_session.module_label,
            "group_label": item.record.attendance_session.group_label,
            "session_date": item.record.attendance_session.session_date.isoformat(),
            "reason": item.reason,
            "status": item.status,
            "rejection_reason": item.rejection_reason,
            "decided_by_name": display_name(item.decided_by),
            "decided_at": item.decided_at.isoformat() if item.decided_at else None,
        }
        for item in justification_queryset[:100]
    ]

    # Options de filtres strictement bornees au perimetre de l'utilisateur.
    if is_staff:
        modules_qs = Module.objects.select_related("teaching_unit__program")
        programs_qs = Program.objects.select_related("department")
        if program_ids is not None:
            modules_qs = modules_qs.filter(teaching_unit__program_id__in=program_ids)
            programs_qs = programs_qs.filter(pk__in=program_ids)
    else:
        modules_qs = Module.objects.filter(
            pk__in=allowed_teacher_modules or set()
        ).select_related("teaching_unit__program")
        programs_qs = Program.objects.filter(
            pk__in={m.teaching_unit.program_id for m in modules_qs}
        ).select_related("department")

    available_modules = [
        {
            "id": mod.pk,
            "code": mod.code,
            "name": mod.name,
            "program_id": mod.teaching_unit.program_id,
        }
        for mod in modules_qs.order_by("code")
    ]
    available_groups = [
        {
            "id": prog.pk,
            "code": prog.code,
            "name": prog.name,
            "department": prog.department.name if prog.department_id else "",
        }
        for prog in programs_qs.order_by("code")
    ]

    can_decide = bool(getattr(user, "is_superuser", False)) or has_role(user, Role.N1)

    return {
        "generated_at": timezone.now().isoformat(),
        "generated_by": display_name(user),
        "filters": {
            "student_id": student_id,
            "group_id": group_id,
            "module_id": module_id,
            "timetable_session_id": timetable_session_id,
            "attendance_session_id": attendance_session_id,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
        },
        "permissions": {
            "can_decide": can_decide,
            "read_only": not can_decide,
        },
        "available_modules": available_modules,
        "available_groups": available_groups,
        "totals": totals,
        "students": list(rows.values()),
        "alerts": alerts,
        "justifications": justifications,
        "decisions": decisions,
    }


def to_csv(report: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Matricule",
            "Etudiant",
            "Seances",
            "Presents",
            "Absents",
            "Justifiees",
            "Non justifiees",
            "En attente",
            "Taux de presence (%)",
        ]
    )
    for row in report["students"]:
        writer.writerow(
            [
                row["matricule"],
                row["name"],
                row["total_sessions"],
                row["present"],
                row["absent"],
                row["justified"],
                row["unjustified"],
                row["pending"],
                row["attendance_rate"],
            ]
        )
    totals = report["totals"]
    writer.writerow(
        [
            "TOTAL",
            f"{totals['students']} etudiant(s)",
            totals["sessions"],
            totals["present"],
            totals["absent"],
            totals["justified"],
            totals["unjustified"],
            totals["pending"],
            totals["attendance_rate"],
        ]
    )
    return "\ufeff" + buffer.getvalue()


def to_pdf(report: dict) -> bytes:
    totals = report["totals"]
    lines = [
        f"Genere le {report['generated_at'][:19].replace('T', ' ')} "
        f"par {report['generated_by'] or '-'}",
        "",
        f"Seances : {totals['sessions']}   Presences : {totals['present']}   "
        f"Absences : {totals['absent']}",
        f"Justifiees : {totals['justified']}   Non justifiees : {totals['unjustified']}   "
        f"En attente : {totals['pending']}",
        f"Taux de presence global : {totals['attendance_rate']} %",
        "-",
    ]
    for row in report["students"]:
        lines.append(
            f"{row['matricule'] or '-'} - {row['name'] or '-'} : "
            f"{row['present']}/{row['total_sessions']} present(s), "
            f"{row['attendance_rate']} % | J {row['justified']} / NJ {row['unjustified']} "
            f"/ attente {row['pending']}"
        )
    if report["alerts"]:
        lines.append("-")
        lines.append("Alertes")
        for alert in report["alerts"]:
            lines.append(f"- {alert['level']} (module {alert['module_id']}) : {alert['message']}")
    if report["decisions"]:
        lines.append("-")
        lines.append("Decisions d'exclusion")
        for decision in report["decisions"]:
            lines.append(
                f"- {decision['reference']} : {decision['status']} - {decision['reason']}"
            )
    return build_pdf("Rapport de presence", lines)
