"""Services du portail mobile (étudiant A1 / professeur A2).

Les écritures de présence passent par ``attendance.services`` (M2) ; ce module
ne fait qu'assembler les réponses attendues par l'application et porter les
règles propres au mobile : risque d'exclusion, alerte de kachf el-ghiyab
(15 minutes + 5 minutes), annonces de groupe, demandes de rattrapage /
changement de salle et déclarations d'absence.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from academic_structure.models import (
    Module,
    Program,
    StudentEnrollment,
    TeachingAssignment,
    current_academic_year,
)
from access_control.models import Enrollment as GroupEnrollment
from attendance.constants import AttendanceMethod, AttendanceStatus
from attendance.models import AbsenceCounter, AttendanceSession
from attendance.permissions import (
    has_role,
    has_scoped_role,
    scope_program_ids,
)
from attendance.services import attendance as attendance_service
from attendance.services.alerts import department_recipients, thresholds
from attendance.services.audit import log as audit_log
from authorization.models import UserRole
from authorization.services import role_codes_for
from core.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from mobile_api.models import StudentGrade
from notifications.models import Notification
from notifications.services import notify, notify_many
from schedule.constants import SessionStatus, SessionType
from schedule.models import Room, ScheduleSession
from schedule.sessions.services import module_context
from workflows.models import WorkflowRequest

ROLE_STUDENT = "A1"
ROLE_TEACHER = "A2"
ROLE_DEPARTMENT = "N1"

#: Deux absences non justifiées : premier signal d'exclusion (badge orange).
RISK_THRESHOLD = 2
#: Délai de kachf el-ghiyab après le début de la séance, puis grâce.
ROLLCALL_MINUTES = 15
GRACE_MINUTES = 5

WEEKDAYS = (
    "الاثنين",
    "الثلاثاء",
    "الأربعاء",
    "الخميس",
    "الجمعة",
    "السبت",
    "الأحد",
)

KIND_LABELS = {
    "makeup": "حصة تعويضية (Rattrapage)",
    "room_change": "تغيير قاعة (Changement de salle)",
}

_NORMALIZED_KINDS = {
    "makeup": "makeup",
    "rattrapage": "makeup",
    "room_change": "room_change",
    "room": "room_change",
    "salle": "room_change",
}


# ---------------------------------------------------------------------------
# Contexte académique
# ---------------------------------------------------------------------------
def level_label(level: int) -> str:
    """Libellé du niveau, par exemple ``3e année``."""
    return f"{level}e année" if level and level > 1 else "1re année"


def group_names_for(user) -> list[str]:
    """Noms de groupes de modules de l'étudiant, du plus fréquent au moins."""
    names = list(
        GroupEnrollment.objects.filter(etudiant=user).values_list(
            "groupe__nom", flat=True
        )
    )
    return [name for name, _count in Counter(names).most_common()]


def academic_profile(user) -> dict | None:
    """Profil académique de l'étudiant : spécialité, niveau, section, groupe."""
    enrollment = (
        StudentEnrollment.objects.filter(
            student=user, status=StudentEnrollment.Status.ACTIVE
        )
        .select_related("program__department", "academic_year")
        .order_by("-academic_year__start_date")
        .first()
    )
    if enrollment is None:
        return None
    program = enrollment.program
    groups = group_names_for(user)
    return {
        "specialty": program.name,
        "specialty_code": program.code,
        "level": enrollment.level,
        "level_label": level_label(enrollment.level),
        "section": f"{program.code}-{enrollment.level}",
        "group": groups[0] if groups else "",
        "groups": groups,
        "academic_year": enrollment.academic_year.label,
        "academic_year_id": enrollment.academic_year_id,
        "department": program.department.name,
        "program_id": program.pk,
        "enrollment_status": enrollment.status,
    }


def student_modules(user) -> list[Module]:
    """Modules du parcours actif de l'étudiant."""
    enrollment = (
        StudentEnrollment.objects.filter(
            student=user, status=StudentEnrollment.Status.ACTIVE
        )
        .order_by("-academic_year__start_date")
        .first()
    )
    if enrollment is None:
        return []
    return list(
        Module.objects.filter(teaching_unit__program_id=enrollment.program_id)
        .select_related("teaching_unit__semester")
        .order_by("code")
    )


def student_profile(user) -> dict:
    """Profil complet attendu à la connexion du portail étudiant."""
    academic = academic_profile(user)
    return {
        "id": user.pk,
        "full_name": user.nom_complet,
        "matricule": user.matricule,
        "email": user.email or "",
        "level": academic["level"] if academic else None,
        "level_label": academic["level_label"] if academic else "",
        "specialty": academic["specialty"] if academic else "",
        "specialty_code": academic["specialty_code"] if academic else "",
        "section": academic["section"] if academic else "",
        "group": academic["group"] if academic else "",
        "groups": academic["groups"] if academic else [],
        "academic_year": academic["academic_year"] if academic else "",
    }


def professor_profile(user) -> dict:
    """Profil complet attendu à la connexion du portail professeur."""
    assignments = list(
        TeachingAssignment.objects.filter(teacher=user)
        .select_related(
            "module__teaching_unit__program__department",
            "module__teaching_unit__semester",
        )
        .order_by("module__code")
    )
    modules: list[dict] = []
    departments: list[str] = []
    seen: set[int] = set()
    responsible = False
    for assignment in assignments:
        module = assignment.module
        if assignment.responsibility == TeachingAssignment.Responsibility.RESPONSABLE:
            responsible = True
        program = module.teaching_unit.program
        if program.department.name not in departments:
            departments.append(program.department.name)
        if module.pk in seen:
            continue
        seen.add(module.pk)
        level = (module.teaching_unit.semester.number + 1) // 2
        modules.append(
            {
                "id": module.pk,
                "code": module.code,
                "name": module.name,
                "full_code": module.full_code,
                "specialty": program.name,
                "specialty_code": program.code,
                "section": f"{program.code}-{level}",
                "level": level,
                "group": "",
            }
        )
    return {
        "id": user.pk,
        "full_name": user.nom_complet,
        "matricule": user.matricule,
        "email": user.email or "",
        "rank": "أستاذ مسؤول" if responsible else "أستاذ",
        "rank_code": "responsable" if responsible else "enseignant",
        "department": departments[0] if departments else "",
        "departments": departments,
        "assigned_modules": modules,
    }


def teaches_modules(user) -> bool:
    return TeachingAssignment.objects.filter(teacher=user).exists()


# ---------------------------------------------------------------------------
# Groupes / destinataires
# ---------------------------------------------------------------------------
def _normalised_group(name: str) -> str:
    return "".join(char for char in str(name or "") if char.isalnum() or char in "-_")


def group_student_ids(program, level: int, academic_year, group: str = "") -> set[int]:
    """Identifiants des inscrits du groupe (promotion entière si pas de groupe).

    Même repli que ``week_sessions`` pour l'emploi du temps : les données de
    démonstration importées de l'ancien emploi du temps portent un niveau
    différent de celui des inscriptions. Si aucune inscription ne correspond
    au niveau de la séance, on retombe sur les inscrits du parcours pour que
    le kachf el-ghiyab du groupe reste utilisable (le niveau de la séance
    n'est alors qu'un héritage de l'import).
    """
    enrollments = StudentEnrollment.objects.filter(
        program=program,
        level=level,
        academic_year=academic_year,
        status=StudentEnrollment.Status.ACTIVE,
    )
    ids = set(enrollments.values_list("student_id", flat=True))
    if not ids:
        enrollments = StudentEnrollment.objects.filter(
            program=program,
            academic_year=academic_year,
            status=StudentEnrollment.Status.ACTIVE,
        )
        ids = set(enrollments.values_list("student_id", flat=True))
    if not group or not ids:
        return ids
    wanted = _normalised_group(group).lower()
    matched = {
        student_id
        for student_id, name in GroupEnrollment.objects.filter(
            etudiant_id__in=ids
        ).values_list("etudiant_id", "groupe__nom")
        if _normalised_group(name).lower() == wanted
    }
    return matched or ids


def effective_group_level(program, level: int, academic_year) -> int:
    """Niveau des inscrits à utiliser pour le groupe.

    Comme ``week_sessions``, on tolère l'ancien emploi du temps importé dont
    le niveau de séance diffère des inscriptions : le niveau des inscrits
    prend alors le dessus pour retrouver un groupe réel.
    """
    if StudentEnrollment.objects.filter(
        program=program,
        level=level,
        academic_year=academic_year,
        status=StudentEnrollment.Status.ACTIVE,
    ).exists():
        return level
    fallback = (
        StudentEnrollment.objects.filter(
            program=program,
            academic_year=academic_year,
            status=StudentEnrollment.Status.ACTIVE,
        )
        .values_list("level", flat=True)
        .first()
    )
    return int(fallback) if fallback else level


def group_students(program, level: int, academic_year, group: str = "") -> list:
    ids = group_student_ids(program, level, academic_year, group)
    if not ids:
        return []
    return list(
        get_user_model()
        .objects.filter(pk__in=ids, is_active=True)
        .order_by("last_name", "first_name")
    )


def program_leaders(program) -> list:
    """Porteurs N1/N2 dont la portée couvre le parcours (dont la direction)."""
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
    ids = list(grants.values_list("user_id", flat=True).distinct())
    if not ids:
        return []
    return list(get_user_model().objects.filter(pk__in=ids, is_active=True))


# ---------------------------------------------------------------------------
# Emploi du temps
# ---------------------------------------------------------------------------
def find_program(
    *, program_id=None, specialty_code: str = "", specialty: str = ""
) -> Program:
    queryset = Program.objects.select_related("department__faculty")
    program = None
    if program_id:
        program = queryset.filter(pk=program_id).first()
    elif specialty_code:
        program = queryset.filter(code__iexact=specialty_code.strip()).first()
    elif specialty:
        program = queryset.filter(name__icontains=specialty.strip()).first()
        if program is None:
            program = queryset.filter(code__iexact=specialty.strip()).first()
    if program is None:
        raise ValidationError({"specialty": ["الشعبة المطلوبة غير موجودة."]})
    return program


def level_from_section(section: str | None, fallback: int = 1) -> int:
    """Niveau déduit de la section (``GL-3`` → 3)."""
    digits = "".join(char for char in reversed(str(section or "")) if char.isdigit())
    if not digits:
        return fallback
    try:
        return int(digits[::-1])
    except ValueError:
        return fallback


def teacher_teaches_program(user, program) -> bool:
    if getattr(user, "is_superuser", False):
        return True
    return TeachingAssignment.objects.filter(
        teacher=user, module__teaching_unit__program=program
    ).exists()


def schedule_payload(session: ScheduleSession) -> dict:
    """Séance de l'emploi du temps professeur : où, qui et quand."""
    start = session.start_time.strftime("%H:%M")
    end = session.end_time.strftime("%H:%M")
    weekday = WEEKDAYS[session.date.isoweekday() - 1] if session.date else ""
    room_code = session.room.code if session.room_id else ""
    room_name = session.room.name if session.room_id else ""
    group = session.group_label or ""
    program = session.program
    who = " — ".join(
        part
        for part in (
            program.name,
            level_label(session.level),
            f"فوج {group}" if group else "الدفعة كاملة",
            session.get_session_type_display(),
        )
    )
    return {
        "id": session.pk,
        "date": session.date,
        "weekday": session.date.isoweekday() if session.date else 0,
        "weekday_label": weekday,
        "start_time": start,
        "end_time": end,
        "when": f"{weekday} {start} - {end}",
        "module_code": session.module.code if session.module_id else "",
        "module_name": session.module.name if session.module_id else "",
        "session_type": session.session_type,
        "session_type_label": session.get_session_type_display(),
        "room_code": room_code,
        "room_name": room_name,
        "where": f"{room_code} — {room_name}" if room_code else "غير محددة",
        "specialty": program.name,
        "specialty_code": program.code,
        "level": session.level,
        "section": f"{program.code}-{session.level}",
        "group": group,
        "who": who,
        "status": session.status,
        "notes": session.notes,
    }


def teaching_sessions(user, *, days_ahead: int = 21, days_back: int = 7):
    """Séances enseignées par l'utilisateur (passées récentes + à venir)."""
    today = timezone.localdate()
    return (
        ScheduleSession.objects.filter(
            teacher=user,
            date__gte=today - timedelta(days=days_back),
            date__lte=today + timedelta(days=days_ahead),
        )
        .exclude(status=SessionStatus.REJECTED)
        .select_related(
            "module",
            "program",
            "room",
            "teacher",
            "original_session",
        )
        .order_by("date", "start_time", "pk")
    )


# ---------------------------------------------------------------------------
# Appel (kachf el-ghiyab) : QR + liste du groupe + risque d'exclusion
# ---------------------------------------------------------------------------
def attendance_session_for(session: ScheduleSession) -> AttendanceSession | None:
    """Feuille de présence liée à la séance (par identité si le créneau a été
    ouvert depuis une autre séance du même module)."""
    sheet = AttendanceSession.objects.filter(timetable_session_id=session.pk).first()
    if sheet is not None:
        return sheet
    return AttendanceSession.objects.filter(
        teacher_id=session.teacher_id,
        module_id=session.module_id,
        program_id=session.program_id,
        level=session.level,
        academic_year_id=session.academic_year_id,
        session_date=session.date,
        slot=session.slot,
    ).first()


def open_rollcall(user, session: ScheduleSession, request=None) -> AttendanceSession:
    """Ouvre (ou retrouve) la feuille du groupe puis active le QR tournant."""
    if not (
        session.teacher_id == user.pk or getattr(user, "is_superuser", False)
    ):
        raise PermissionDeniedError("لا يمكنك فتح كشف غياب لحصة لا تدرّسها.")
    level = effective_group_level(
        session.program, session.level, session.academic_year
    )
    student_ids = group_student_ids(
        session.program, level, session.academic_year, session.group_label
    )
    sheet = attendance_service.open_session(
        teacher=user,
        module=session.module,
        program=session.program,
        level=level,
        academic_year=session.academic_year,
        slot=session.slot,
        session_date=session.date,
        method=AttendanceMethod.QR,
        student_ids=student_ids,
        timetable_session_id=session.pk,
    )
    attendance_service.start_qr(sheet, user, request=request)
    return sheet


def _risk_label(unjustified: int, threshold: int) -> str:
    if unjustified <= 0:
        return ""
    return f"مهدد بالإقصاء: {unjustified}/{threshold} غيابات"


def rollcall_payload(
    session: ScheduleSession, sheet: AttendanceSession
) -> dict:
    """QR courant + appel du groupe avec le risque d'exclusion (Feature #5)."""
    limits = thresholds()
    threshold = limits["MAX_UNJUSTIFIED"]
    roster = attendance_service.roster_status(sheet)
    student_ids = [
        int(item["student_id"])
        for item in roster
        if item.get("student_id") is not None
    ]
    counters = {
        counter.student_id: counter
        for counter in AbsenceCounter.objects.filter(
            module_id=sheet.module_id, student_id__in=student_ids
        )
    }
    students: list[dict] = []
    present = absent = at_risk = 0
    for item in roster:
        counter = counters.get(int(item["student_id"])) if item.get("student_id") else None
        unjustified = counter.unjustified_count if counter else 0
        risk = unjustified >= RISK_THRESHOLD
        if risk:
            at_risk += 1
        if item.get("status") == AttendanceStatus.PRESENT:
            present += 1
        elif item.get("status") == AttendanceStatus.ABSENT:
            absent += 1
        students.append(
            {
                **item,
                "unjustified_count": unjustified,
                "at_exclusion_risk": risk,
                "exclusion_label": _risk_label(unjustified, threshold),
            }
        )
    state = attendance_service.qr_payload(sheet)
    program = session.program
    return {
        "attendance_session_id": sheet.pk,
        "session_id": session.pk,
        "module_code": sheet.module.code if sheet.module_id else "",
        "module_label": sheet.module_label,
        "group_label": sheet.group_label,
        "group": {
            "specialty": program.name,
            "specialty_code": program.code,
            "level": session.level,
            "section": f"{program.code}-{session.level}",
            "group": session.group_label,
        },
        "is_open": sheet.is_open,
        "qr_active": sheet.qr_active,
        "qr": {
            "token": state.get("token", ""),
            "svg": state.get("svg"),
            "expires_in": state.get("expires_in", 0),
            "rotation_seconds": state.get("rotation_seconds", 0),
        },
        "students": students,
        "counts": {
            "total": len(students),
            "present": present,
            "absent": absent,
            "pending": len(students) - present - absent,
            "at_risk": at_risk,
        },
        "exclusion_threshold": threshold,
        "risk_threshold": RISK_THRESHOLD,
    }


def toggle_attendance(
    user,
    session: ScheduleSession,
    *,
    status: str,
    student_id=None,
    matricule: str | None = None,
    request=None,
) -> dict:
    """Bascule manuelle Présent / Absent depuis l'appel du groupe."""
    sheet = attendance_session_for(session)
    if sheet is None:
        raise NotFoundError("لم يتم فتح كشف الغياب لهذه الحصة بعد.")
    attendance_service.set_status(
        sheet,
        user,
        student_id=student_id,
        matricule=matricule,
        status=str(status or "").upper(),
        request=request,
    )
    return rollcall_payload(session, sheet)


# ---------------------------------------------------------------------------
# Alerte 15 minutes + 5 minutes (kachf el-ghiyab non ouvert)
# ---------------------------------------------------------------------------
def _start_at(session: ScheduleSession) -> datetime:
    tz = timezone.get_current_timezone()
    return timezone.make_aware(
        datetime.combine(session.date, session.start_time), tz
    )


def rollcall_deadline(session: ScheduleSession, now=None) -> dict | None:
    """État du délai : None avant 15 minutes, sinon alerte (avec ou sans grâce)."""
    moment = now or timezone.now()
    start = _start_at(session)
    if moment < start:
        return None
    deadline_at = start + timedelta(minutes=ROLLCALL_MINUTES)
    grace_deadline_at = deadline_at + timedelta(minutes=GRACE_MINUTES)
    if moment < deadline_at:
        return None
    sheet = attendance_session_for(session)
    if sheet is not None and sheet.records.exists():
        return None
    overdue = moment >= grace_deadline_at
    return {
        "session_id": session.pk,
        "module_label": session.module_label if hasattr(session, "module_label") else (
            session.module.name if session.module_id else ""
        ),
        "module_code": session.module.code if session.module_id else "",
        "group_label": session.group_label,
        "where": f"{session.room.code} — {session.room.name}" if session.room_id else "",
        "started_at": start,
        "deadline_at": deadline_at,
        "grace_deadline_at": grace_deadline_at,
        "remaining_seconds": max(0, int((deadline_at - moment).total_seconds())),
        "grace_remaining_seconds": max(
            0, int((grace_deadline_at - moment).total_seconds())
        ),
        "stage": "OVERDUE" if overdue else "URGENT",
        "sheet_open": sheet is not None,
        "message": (
            "تنبيه: لم تقم بكشف الغياب بعد مرور 15 دقيقة. "
            "لديك 5 دقائق إضافية لإتمامه قبل تسجيلك غائباً تلقائياً."
            if not overdue
            else (
                "انتهت المهلة: تم تسجيلك غائباً عن كشف الغياب لعدم إتمامه "
                "خلال 15 دقيقة + 5 دقائق إضافية."
            )
        ),
    }


def _notify_deadline(session: ScheduleSession, info: dict) -> None:
    stage = info["stage"]
    notify(
        recipient=session.teacher,
        title="تنبيه كشف الغياب",
        message=info["message"],
        category=Notification.Category.ACADEMIQUE,
        level="error",
        target_type="schedule_session",
        target_id=str(session.pk),
        payload={
            "kind": "rollcall_deadline",
            "stage": stage,
            "session_id": session.pk,
            "deadline_at": info["deadline_at"].isoformat(),
            "grace_deadline_at": info["grace_deadline_at"].isoformat(),
        },
        dedup_key=f"rollcall-deadline:{stage}:{session.pk}",
    )
    if stage != "OVERDUE":
        return
    leaders = department_recipients(session.module)
    if leaders:
        notify_many(
            leaders,
            title="كشف غياب متأخر",
            message=(
                f"لم يُفتح كشف الغياب لحصة {session.module.name} "
                f"({session.date:%d/%m/%Y} {session.start_time:%H:%M}) "
                f"للأستاذ {session.teacher.nom_complet} في الآجال."
            ),
            category=Notification.Category.ACADEMIQUE,
            level="warning",
            target_type="schedule_session",
            target_id=str(session.pk),
            payload={"kind": "rollcall_overdue", "session_id": session.pk},
        )
    audit_log(
        system_actor(session.teacher),
        "ROLLCALL_OVERDUE",
        target=session,
        session_id=session.pk,
    )


def system_actor(teacher):
    """Acteur d'audit : l'enseignant concerné (alerte automatique)."""
    return teacher


def pending_rollcalls(user, now=None, *, notify_alerts: bool = True) -> list[dict]:
    """Séances du jour dont le kachf el-ghiyab est en retard (15 min / 20 min)."""
    moment = now or timezone.now()
    day = timezone.localdate(moment)
    sessions = (
        ScheduleSession.objects.filter(
            teacher=user, date=day, status=SessionStatus.PUBLISHED
        )
        .select_related("module", "program", "room", "teacher")
        .order_by("start_time", "pk")
    )
    alerts: list[dict] = []
    for session in sessions:
        info = rollcall_deadline(session, moment)
        if info is None:
            continue
        alerts.append(info)
        if notify_alerts:
            _notify_deadline(session, info)
    return alerts


# ---------------------------------------------------------------------------
# Historique d'appel
# ---------------------------------------------------------------------------
def attendance_history(user, limit: int = 50) -> list[dict]:
    rows = (
        AttendanceSession.objects.filter(teacher=user)
        .select_related("module")
        .annotate(
            registered=Count("records"),
            present=Count(
                "records", filter=Q(records__status=AttendanceStatus.PRESENT)
            ),
        )
        .order_by("-session_date", "-pk")[:limit]
    )
    return [
        {
            "id": sheet.pk,
            "session_date": sheet.session_date,
            "module_code": sheet.module.code if sheet.module_id else "",
            "module_label": sheet.module_label,
            "group_label": sheet.group_label,
            "registered": sheet.registered,
            "present": sheet.present,
            "absent": sheet.registered - sheet.present,
            "is_open": sheet.is_open,
            "qr_active": sheet.qr_active,
        }
        for sheet in rows
    ]


# ---------------------------------------------------------------------------
# Feature #1 — annonce immédiate à un groupe / une section
# ---------------------------------------------------------------------------
def broadcast_announcement(user, data: dict, request=None) -> dict:
    program = find_program(
        program_id=data.get("program_id"),
        specialty_code=str(data.get("specialty_code") or ""),
        specialty=str(data.get("specialty") or ""),
    )
    if not teacher_teaches_program(user, program):
        raise PermissionDeniedError(
            "لا يمكنك إرسال إعلان إلى شعبة لا تدرّس فيها."
        )
    level = int(data.get("level") or level_from_section(data.get("section")))
    group = str(data.get("group") or "").strip()
    title = str(data.get("title") or "").strip() or "إعلان عاجل للفوج"
    message = str(data.get("message") or "").strip()
    if not message:
        raise ValidationError({"message": ["نص الإعلان مطلوب."]})

    academic_year = current_academic_year()
    if academic_year is None:
        raise ValidationError({"detail": ["لا توجد سنة جامعية حالية."]})
    students = group_students(program, level, academic_year, group)
    if not students:
        raise ValidationError(
            {"group": ["لا يوجد طلبة مطابقون لهذه الشعبة وهذا الفوج."]}
        )

    section = f"{program.code}-{level}"
    notifications = notify_many(
        students,
        title=title,
        message=message,
        category=Notification.Category.ACADEMIQUE,
        level="warning",
        target_type="group_announcement",
        target_id=f"{program.pk}:{section}:{group}",
        payload={
            "kind": "group_announcement",
            "specialty": program.name,
            "specialty_code": program.code,
            "section": section,
            "group": group,
            "teacher": user.nom_complet,
            "sent_at": timezone.now().isoformat(),
        },
    )
    audit_log(
        user,
        "GROUP_ANNOUNCEMENT_SENT",
        target=program,
        request=request,
        recipients=len(notifications),
    )
    return {
        "sent": len(notifications),
        "recipients": len(students),
        "specialty": program.name,
        "specialty_code": program.code,
        "section": section,
        "group": group,
        "title": title,
        "message": message,
    }


# ---------------------------------------------------------------------------
# Feature #2 — rattrapage / changement de salle soumis au département (N1)
# ---------------------------------------------------------------------------
def _as_date(value) -> date | None:
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _as_time(value) -> time | None:
    if isinstance(value, time):
        return value
    raw = str(value or "").strip()
    if not raw:
        return None
    for pattern in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(raw, pattern).time()
        except ValueError:
            continue
    return None


def _find_room(value: str) -> Room | None:
    if not value:
        return None
    return Room.objects.filter(
        Q(code__iexact=value) | Q(name__iexact=value)
    ).first()


def create_schedule_request(user, data: dict, request=None) -> dict:
    kind = _NORMALIZED_KINDS.get(str(data.get("kind") or "").strip().lower())
    if kind is None:
        raise ValidationError(
            {"kind": ["القيمة المطلوبة: makeup أو room_change."]}
        )
    session = None
    if data.get("session_id"):
        session = (
            ScheduleSession.objects.select_related("module", "program", "room")
            .filter(pk=data["session_id"])
            .first()
        )
        if session is None:
            raise NotFoundError("الحصة المطلوبة غير موجودة.")
        if not (
            session.teacher_id == user.pk
            or getattr(user, "is_superuser", False)
        ):
            raise PermissionDeniedError("يمكنك طلب تعويض لحصصك فقط.")
        program = session.program
    else:
        program = find_program(
            program_id=data.get("program_id"),
            specialty_code=str(data.get("specialty_code") or ""),
            specialty=str(data.get("specialty") or ""),
        )
        if not teacher_teaches_program(user, program):
            raise PermissionDeniedError(
                "لا يمكنك طلب تعويض في شعبة لا تدرّس فيها."
            )

    module = session.module if session is not None else None
    if module is None and data.get("module_id"):
        module = Module.objects.filter(pk=data["module_id"]).first()
    if module is None:
        module = (
            Module.objects.filter(teaching_unit__program=program)
            .order_by("code")
            .first()
        )
    if module is None:
        raise ValidationError({"module": ["لا توجد وحدة للتدريس في هذه الشعبة."]})

    preferred_date = _as_date(
        data.get("preferred_date") or data.get("date") or data.get("session_date")
    )
    start_time = _as_time(data.get("start_time"))
    end_time = _as_time(data.get("end_time"))
    if preferred_date is None or start_time is None or end_time is None:
        raise ValidationError(
            {"preferred_date": ["التاريخ ووقت البداية والنهاية مطلوبة."]}
        )
    if end_time <= start_time:
        raise ValidationError(
            {"end_time": ["وقت النهاية يجب أن يكون بعد وقت البداية."]}
        )
    room = _find_room(str(data.get("room") or "").strip())
    if room is None and kind == "room_change" and session is not None:
        room = session.room
    if room is None:
        raise ValidationError({"room": ["القاعة المطلوبة غير موجودة."]})

    level = session.level if session is not None else int(
        data.get("level") or level_from_section(data.get("section"))
    )
    group = session.group_label if session is not None else str(
        data.get("group") or ""
    )
    reason = str(data.get("reason") or "").strip()

    payload = {
        "kind": kind,
        "kind_label": KIND_LABELS[kind],
        "session_id": session.pk if session is not None else None,
        "module_id": module.pk,
        "module_code": module.code,
        "module_name": module.name,
        "program_id": program.pk,
        "program_code": program.code,
        "specialty": program.name,
        "level": level,
        "section": f"{program.code}-{level}",
        "group": group,
        "preferred_date": preferred_date.isoformat(),
        "start_time": start_time.strftime("%H:%M"),
        "end_time": end_time.strftime("%H:%M"),
        "room": room.code,
        "room_name": room.name,
        "reason": reason,
    }
    with transaction.atomic():
        workflow = WorkflowRequest.objects.create(
            request_type=WorkflowRequest.Type.OTHER,
            title=f"{KIND_LABELS[kind]} — {module.code}",
            description=reason[:1000],
            payload=payload,
            submitted_by=user,
            target_type="schedule_request",
        )
        workflow.target_id = str(workflow.pk)
        workflow.save(update_fields=["target_id", "updated_at"])

    leaders = program_leaders(program)
    if leaders:
        notify_many(
            leaders,
            title="طلب تعويض / تغيير قاعة",
            message=(
                f"طلب جديد من {user.nom_complet} : {KIND_LABELS[kind]} — "
                f"{module.name} — {preferred_date:%d/%m/%Y} "
                f"{payload['start_time']}-{payload['end_time']} — "
                f"القاعة {room.code}."
            ),
            category=Notification.Category.ACADEMIQUE,
            level="info",
            target_type="schedule_request",
            target_id=str(workflow.pk),
            payload={"workflow_id": workflow.pk, "kind": kind},
        )
    audit_log(
        user,
        "SCHEDULE_REQUEST_SUBMITTED",
        target=workflow,
        request=request,
        kind=kind,
    )
    return {
        "id": workflow.pk,
        "status": workflow.status,
        "kind": kind,
        "kind_label": KIND_LABELS[kind],
        "module_code": module.code,
        "module_name": module.name,
        "specialty": program.name,
        "section": payload["section"],
        "group": group,
        "preferred_date": preferred_date,
        "start_time": payload["start_time"],
        "end_time": payload["end_time"],
        "room": room.code,
        "reason": reason,
        "message": "تم إرسال الطلب إلى رئيس القسم (N1).",
    }


def schedule_requests_for(user) -> list[dict]:
    queryset = WorkflowRequest.objects.filter(
        target_type="schedule_request"
    ).select_related("submitted_by")
    scope = scope_program_ids(user) if has_role(
        user, "N1", "N2", "N3"
    ) else set()
    own_ids: set[int] = set()
    if scope is None:
        rows = list(queryset.order_by("-created_at")[:200])
    else:
        rows = []
        for workflow in queryset.order_by("-created_at")[:500]:
            payload = workflow.payload or {}
            program_id = int(payload.get("program_id") or 0)
            if workflow.submitted_by_id == user.pk or program_id in scope:
                rows.append(workflow)
            if workflow.submitted_by_id == user.pk:
                own_ids.add(workflow.pk)
            if len(rows) >= 200:
                break
    results = []
    for workflow in rows:
        payload = workflow.payload or {}
        results.append(
            {
                "id": workflow.pk,
                "status": workflow.status,
                "kind": payload.get("kind", ""),
                "kind_label": payload.get("kind_label", ""),
                "module_code": payload.get("module_code", ""),
                "module_name": payload.get("module_name", ""),
                "specialty": payload.get("specialty", ""),
                "section": payload.get("section", ""),
                "group": payload.get("group", ""),
                "preferred_date": payload.get("preferred_date"),
                "start_time": payload.get("start_time", ""),
                "end_time": payload.get("end_time", ""),
                "room": payload.get("room", ""),
                "reason": payload.get("reason", ""),
                "submitted_by": workflow.submitted_by.nom_complet,
                "mine": workflow.submitted_by_id == user.pk,
                "created_at": workflow.created_at,
                "decision_reason": workflow.decision_reason,
            }
        )
    return results


def decide_schedule_request(
    reviewer, request_id: int, *, action: str, reason: str = "", request=None
) -> dict:
    normalized = str(action or "").strip().lower()
    if normalized in {"approve", "approved", "accepter", "accept"}:
        approve = True
    elif normalized in {"reject", "rejected", "refuser", "refuse"}:
        approve = False
    else:
        raise ValidationError(
            {"action": ["القيمة المطلوبة: approve أو reject."]}
        )
    reason = (reason or "").strip()
    if not approve and not reason:
        raise ValidationError({"reason": ["سبب الرفض مطلوب."]})

    with transaction.atomic():
        workflow = (
            WorkflowRequest.objects.select_for_update()
            .filter(pk=request_id, target_type="schedule_request")
            .first()
        )
        if workflow is None:
            raise NotFoundError("الطلب غير موجود.")
        if workflow.status != WorkflowRequest.Status.SUBMITTED:
            raise ConflictError("تمت معالجة هذا الطلب مسبقًا.")
        payload = workflow.payload or {}
        program = Program.objects.select_related("department__faculty").filter(
            pk=payload.get("program_id")
        ).first()
        if program is None:
            raise NotFoundError("الشعبة المرتبطة بالطلب غير موجودة.")
        if not has_scoped_role(reviewer, (ROLE_DEPARTMENT,), program):
            raise PermissionDeniedError(
                "فقط رئيس القسم (N1) المعني يمكنه البت في هذا الطلب."
            )

        applied = None
        if approve:
            applied = _apply_schedule_request(workflow, reviewer, reason)
        workflow.status = (
            WorkflowRequest.Status.APPROVED
            if approve
            else WorkflowRequest.Status.REJECTED
        )
        workflow.decided_by = reviewer
        workflow.decided_at = timezone.now()
        workflow.decision_reason = reason
        workflow.save(
            update_fields=[
                "status",
                "decided_by",
                "decided_at",
                "decision_reason",
                "updated_at",
            ]
        )

    label = KIND_LABELS.get(payload.get("kind", ""), "طلب")
    outcome = "تمت الموافقة على" if approve else "تم رفض"
    detail = f" {reason}" if reason else ""
    notify(
        recipient=workflow.submitted_by,
        title="قرار على طلب التعويض",
        message=f"{outcome} طلبك: {label}.{detail}",
        category=Notification.Category.ACADEMIQUE,
        level="success" if approve else "warning",
        target_type="schedule_request",
        target_id=str(workflow.pk),
        payload={"workflow_id": workflow.pk, "status": workflow.status},
    )

    if applied is not None:
        students = group_students(
            program,
            int(payload.get("level") or 1),
            applied.academic_year,
            payload.get("group") or "",
        )
        if students:
            notify_many(
                students,
                title="تحديث في الجدول الزمني",
                message=(
                    f"{label} : {applied.module.name if applied.module_id else ''} "
                    f"— {applied.date:%d/%m/%Y} "
                    f"{applied.start_time:%H:%M}-{applied.end_time:%H:%M}."
                ),
                category=Notification.Category.ACADEMIQUE,
                level="info",
                target_type="schedule_session",
                target_id=str(applied.pk),
                payload={"session_id": applied.pk},
            )

    audit_log(
        reviewer,
        "SCHEDULE_REQUEST_DECIDED",
        target=workflow,
        request=request,
        decision=workflow.status,
    )
    return {
        "id": workflow.pk,
        "status": workflow.status,
        "kind": payload.get("kind", ""),
        "applied_session": schedule_payload(applied) if applied is not None else None,
        "message": (
            "تم قبول الطلب وتحديث الجدول الزمني."
            if approve
            else "تم رفض الطلب."
        ),
    }


def _apply_schedule_request(workflow, reviewer, reason: str) -> ScheduleSession:
    payload = workflow.payload or {}
    kind = payload.get("kind")
    room = _find_room(str(payload.get("room") or ""))
    day = _as_date(payload.get("preferred_date"))
    start = _as_time(payload.get("start_time"))
    end = _as_time(payload.get("end_time"))
    original = (
        ScheduleSession.objects.select_related("room", "module")
        .filter(pk=payload.get("session_id"))
        .first()
    )

    if kind == "room_change":
        if original is None:
            raise NotFoundError("الحصة الأصلية غير موجودة.")
        if room is None:
            raise ValidationError({"room": ["القاعة المطلوبة غير موجودة."]})
        original.room = room
        original.decision_reason = (
            reason or "تمت الموافقة على تغيير القاعة."
        )[:255]
        original.updated_by = reviewer
        original.revision = (original.revision or 0) + 1
        original.save(
            update_fields=[
                "room",
                "decision_reason",
                "updated_by",
                "revision",
                "updated_at",
            ]
        )
        return original

    module = (
        Module.objects.select_related("teaching_unit__semester__academic_year")
        .filter(pk=payload.get("module_id"))
        .first()
    )
    if module is None and original is not None:
        module = original.module
    if module is None:
        raise NotFoundError("الوحدة المرتبطة بالطلب غير موجودة.")
    context = module_context(module)
    if day is None or start is None or end is None:
        raise ValidationError({"preferred_date": ["بيانات التوقيت غير مكتملة."]})
    room = room or (original.room if original is not None else None)
    if room is None:
        raise ValidationError({"room": ["يجب تحديد قاعة معتمدة."]})
    try:
        return ScheduleSession.objects.create(
            module=module,
            program=context["program"],
            semester=context["semester"],
            academic_year=context["academic_year"],
            level=int(payload.get("level") or context["level"]),
            group_label=str(payload.get("group") or "")[:16],
            teacher=workflow.submitted_by,
            room=room,
            session_type=(
                original.session_type if original is not None else SessionType.TD
            ),
            date=day,
            start_time=start,
            end_time=end,
            status=SessionStatus.DRAFT,
            notes="حصة تعويضية معتمدة من القسم (Rattrapage).",
            is_makeup=original is not None,
            original_session=original,
            decision_reason=(reason or "تمت الموافقة على حصة تعويضية.")[:255],
            created_by=reviewer,
            updated_by=reviewer,
        )
    except IntegrityError as exc:
        raise ConflictError(
            "توجد حصة تعويضية نشطة لهذه الحصة بالفعل."
        ) from exc


# ---------------------------------------------------------------------------
# Feature #3 — déclaration anticipée d'absence
# ---------------------------------------------------------------------------
def declare_absence(user, data: dict, request=None) -> dict:
    day = _as_date(
        data.get("date") or data.get("absence_date") or data.get("session_date")
    )
    reason = str(data.get("reason") or "").strip()
    if day is None:
        raise ValidationError({"date": ["تاريخ الغياب مطلوب."]})
    if not reason:
        raise ValidationError({"reason": ["سبب الغياب مطلوب."]})

    sessions = ScheduleSession.objects.filter(teacher=user, date=day).exclude(
        status=SessionStatus.REJECTED
    ).select_related("module__teaching_unit__program__department", "room")
    session_ids = data.get("session_ids") or []
    if session_ids:
        sessions = sessions.filter(pk__in=session_ids)
    sessions = list(sessions)

    programmes = {}
    for session in sessions:
        programmes[session.program_id] = session.program

    if not sessions and not programmes:
        program = None
        if data.get("program_id") or data.get("specialty_code") or data.get("specialty"):
            program = find_program(
                program_id=data.get("program_id"),
                specialty_code=str(data.get("specialty_code") or ""),
                specialty=str(data.get("specialty") or ""),
            )
            programmes[program.pk] = program

    if not programmes:
        raise ValidationError(
            {"date": ["لا توجد حصص مبرمجة لك في هذا التاريخ."]}
        )

    payload = {
        "date": day.isoformat(),
        "reason": reason,
        "session_ids": [session.pk for session in sessions],
        "program_ids": sorted(programmes),
        "sessions": [
            {
                "id": session.pk,
                "module": session.module.name,
                "time": f"{session.start_time:%H:%M}-{session.end_time:%H:%M}",
            }
            for session in sessions
        ],
    }
    with transaction.atomic():
        workflow = WorkflowRequest.objects.create(
            request_type=WorkflowRequest.Type.OTHER,
            title=f"إبلاغ مسبق عن غياب — {day:%d/%m/%Y}",
            description=reason[:1000],
            payload=payload,
            submitted_by=user,
            target_type="absence_declaration",
        )
        workflow.target_id = str(workflow.pk)
        workflow.save(update_fields=["target_id", "updated_at"])

    admins: dict[int, object] = {}
    students: dict[int, object] = {}
    academic_year = current_academic_year()
    for session in sessions:
        for leader in department_recipients(session.module):
            admins[leader.pk] = leader
    for program in programmes.values():
        for leader in program_leaders(program):
            admins[leader.pk] = leader
        if academic_year is not None:
            level = (
                sessions[0].level
                if sessions
                else int(data.get("level") or level_from_section(data.get("section")))
            )
            for student in group_students(
                program, level, academic_year, str(data.get("group") or "")
            ):
                students[student.pk] = student

    if admins:
        notify_many(
            list(admins.values()),
            title="إبلاغ مسبق عن غياب أستاذ",
            message=(
                f"أبلغ الأستاذ {user.nom_complet} عن غياب مسبق يوم "
                f"{day:%d/%m/%Y}. السبب: {reason}"
            ),
            category=Notification.Category.ACADEMIQUE,
            level="warning",
            target_type="absence_declaration",
            target_id=str(workflow.pk),
            payload={"workflow_id": workflow.pk, "date": day.isoformat()},
        )
    if students:
        notify_many(
            list(students.values()),
            title="غياب الأستاذ",
            message=(
                f"سيغيب الأستاذ {user.nom_complet} يوم {day:%d/%m/%Y}. "
                f"السبب: {reason}"
            ),
            category=Notification.Category.ACADEMIQUE,
            level="warning",
            target_type="absence_declaration",
            target_id=str(workflow.pk),
            payload={"workflow_id": workflow.pk, "date": day.isoformat()},
        )
    audit_log(
        user,
        "ABSENCE_DECLARED",
        target=workflow,
        request=request,
        date=day.isoformat(),
    )
    return {
        "id": workflow.pk,
        "date": day.isoformat(),
        "reason": reason,
        "sessions": len(sessions),
        "notified_admins": len(admins),
        "notified_students": len(students),
        "message": "تم إبلاغ الإدارة والطلبة المعنيين مسبقاً.",
    }


# ---------------------------------------------------------------------------
# Notes (lecture seule), absences, notifications
# ---------------------------------------------------------------------------
def _decimal(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def grades_payload(user) -> dict:
    """Notes module par module — aucune écriture n'est exposée."""
    modules = student_modules(user)
    grades = {
        grade.module_id: grade
        for grade in StudentGrade.objects.filter(
            student=user, module_id__in=[module.pk for module in modules]
        )
    }
    rows = []
    for module in modules:
        grade = grades.get(module.pk)
        rows.append(
            {
                "module_id": module.pk,
                "module_code": module.code,
                "module_name": module.name,
                "full_code": module.full_code,
                "credits": module.credits,
                "td": _decimal(grade.td) if grade else None,
                "tp": _decimal(grade.tp) if grade else None,
                "exam": _decimal(grade.exam) if grade else None,
                "moyenne": grade.moyenne if grade else None,
                "updated_at": grade.updated_at if grade else None,
            }
        )
    return {
        "count": len(rows),
        "scale": 20,
        "read_only": True,
        "academic": academic_profile(user),
        "grades": rows,
    }


def absences_payload(user) -> dict:
    """Compteurs justifiées / non justifiées et risque d'exclusion."""
    limits = thresholds()
    threshold = limits["MAX_UNJUSTIFIED"]
    counters = (
        AbsenceCounter.objects.filter(student=user)
        .select_related("module")
        .order_by("-unjustified_count", "module__code")
    )
    rows = []
    for counter in counters:
        rows.append(
            {
                "module_id": counter.module_id,
                "module_code": counter.module.code,
                "module_name": counter.module.name,
                "total_sessions": counter.total_sessions,
                "present_count": counter.present_count,
                "absent_count": counter.absent_count,
                "justified_count": counter.justified_count,
                "unjustified_count": counter.unjustified_count,
                "pending_count": counter.pending_count,
                "absence_rate": _decimal(counter.absence_rate),
                "at_exclusion_risk": counter.unjustified_count >= RISK_THRESHOLD,
                "excluded": counter.unjustified_count >= threshold,
                "threshold": threshold,
                "remaining_before_threshold": max(
                    0, threshold - counter.unjustified_count
                ),
                "exclusion_label": _risk_label(
                    counter.unjustified_count, threshold
                ),
            }
        )
    return {
        "count": len(rows),
        "risk_threshold": RISK_THRESHOLD,
        "threshold": threshold,
        "counters": rows,
    }


def notifications_payload(user, limit: int = 100) -> dict:
    queryset = Notification.objects.filter(recipient=user).order_by("-created_at")
    unread = queryset.filter(read_at__isnull=True).count()
    rows = []
    for notification in queryset[:limit]:
        rows.append(
            {
                "id": notification.pk,
                "title": notification.title,
                "message": notification.message,
                "category": notification.category,
                "level": notification.level,
                "is_read": notification.read_at is not None,
                "read_at": notification.read_at,
                "created_at": notification.created_at,
                "target_type": notification.target_type,
                "target_id": notification.target_id,
                "payload": notification.payload or {},
            }
        )
    return {"unread": unread, "count": len(rows), "notifications": rows}
