"""B1 - Rapports de presence par etudiant / groupe / module / seance / periode."""
from __future__ import annotations

import csv
import io
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from ..constants import AttendanceStatus, JustificationStatus, Role
from ..models import AttendanceAlert, AttendanceRecord, ExclusionCase
from ..permissions import display_name, has_role, scope_program_ids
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
    queryset = AttendanceRecord.objects.select_related(
        "attendance_session", "justification", "student"
    ).order_by("attendance_session__session_date", "student_name", "matricule")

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

    #: ``None`` = portee globale (N3 / superutilisateur).
    program_ids: set[int] | None = None
    if has_role(user, Role.STUDENT):
        queryset = queryset.filter(student_id=getattr(user, "pk", None))
    elif has_role(user, Role.N1, Role.N2, Role.N3):
        program_ids = scope_program_ids(user)
        if program_ids is not None:
            queryset = queryset.filter(attendance_session__program_id__in=program_ids)
    elif has_role(user, Role.TEACHER):
        queryset = queryset.filter(attendance_session__teacher_id=getattr(user, "pk", None))
    else:
        queryset = queryset.none()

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
    alert_queryset = AttendanceAlert.objects.filter(student_id__in=student_ids)
    case_queryset = ExclusionCase.objects.filter(student_id__in=student_ids)
    if module_id:
        alert_queryset = alert_queryset.filter(module_id=module_id)
        case_queryset = case_queryset.filter(module_id=module_id)
    if program_ids is not None:
        alert_queryset = alert_queryset.filter(
            module__teaching_unit__program_id__in=program_ids
        )
        case_queryset = case_queryset.filter(
            module__teaching_unit__program_id__in=program_ids
        )
    if has_role(user, Role.STUDENT):
        alert_queryset = alert_queryset.filter(student_id=getattr(user, "pk", None))
        case_queryset = case_queryset.filter(student_id=getattr(user, "pk", None))

    alerts = [
        {
            "id": alert.pk,
            "student_id": alert.student_id,
            "module_id": alert.module_id,
            "level": alert.level,
            "audience": alert.audience,
            "message": alert.message,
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
        "totals": totals,
        "students": list(rows.values()),
        "alerts": alerts,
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
