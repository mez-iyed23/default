"""M1 (presentiel) et M2 (QR) - enregistrement des presences.

Le groupe d'une seance est l'inscription P1 : (parcours, niveau, annee
academique). L'enseignant doit etre affecte au module pour l'annee
(``academic_structure.TeachingAssignment``).
"""
from __future__ import annotations

import base64
from datetime import datetime, time, timedelta
from typing import Any, Iterable

from academic_structure.models import (
    DebtEnrollment,
    StudentEnrollment,
    TeachingAssignment,
    current_academic_year,
)
from django.apps import apps
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .. import qr
from ..constants import (
    AbsenceState,
    AttendanceMethod,
    AttendanceStatus,
    Role,
    SessionStatus,
)
from ..exceptions import (
    AttendanceWindowClosed,
    DuplicateAttendance,
    InvalidQrToken,
    NotInGroup,
    QrNotStarted,
    SessionClosed,
    TeacherDeclaredAbsent,
)
from ..models import AttendanceRecord, AttendanceSession
from ..permissions import has_role
from .alerts import evaluate, evaluate_many
from .audit import log
from .counters import recalculate, recalculate_students
from .progres import enqueue_session

VALID_STATUSES = {AttendanceStatus.PRESENT, AttendanceStatus.ABSENT}

#: RG-09 : la feuille s'ouvre et les scans sont acceptes du debut planifie de
#: la seance jusqu'a 15 minutes apres, borne incluse (``debut + 15 min`` est
#: accepte, ``debut + 15 min + 1 s`` est refuse).
ATTENDANCE_WINDOW_MINUTES = 15
ATTENDANCE_WINDOW = timedelta(minutes=ATTENDANCE_WINDOW_MINUTES)

#: Champs de la feuille modifies par les operations concurrentes.
_MUTABLE_SESSION_FIELDS = (
    "status",
    "method",
    "qr_secret",
    "qr_started_at",
    "qr_closed_at",
    "closed_at",
    "roster",
)


def _lock(session: AttendanceSession) -> AttendanceSession:
    """Verrouille la feuille et recharge son etat (a appeler dans une transaction).

    Serialise marquage, scan, cloture et ouverture/fermeture du QR : sans ce
    verrou, une presence pouvait etre creee apres la cloture (compteurs deja
    calcules) ou deux clotures concurrentes creer des absences en double.
    L'instance de l'appelant est mise a jour (les relations deja chargees sont
    conservees).
    """
    AttendanceSession.objects.select_for_update().filter(pk=session.pk).values_list(
        "pk", flat=True
    ).get()
    session.refresh_from_db(fields=_MUTABLE_SESSION_FIELDS)
    return session


def _new_record(session: AttendanceSession, entry: dict, status: str, method: str, actor):
    return AttendanceRecord(
        attendance_session=session,
        student_id=entry["id"],
        matricule=entry.get("matricule", ""),
        student_name=entry.get("name", ""),
        status=status,
        method=method,
        absence_state=(
            AbsenceState.NONE if status == AttendanceStatus.PRESENT else AbsenceState.UNJUSTIFIED
        ),
        marked_by=actor if getattr(actor, "is_authenticated", False) else None,
        marked_at=timezone.now(),
    )


def _insert_records(records: list[AttendanceRecord], *, message: str | None = None) -> None:
    """Insere dans un point de sauvegarde : un doublon concurrent devient un 409.

    La contrainte unique (feuille, etudiant) reste la garantie finale ; le
    point de sauvegarde evite de corrompre la transaction de la requete
    (``ATOMIC_REQUESTS``) lorsque la contrainte est violee.
    """
    if not records:
        return
    try:
        with transaction.atomic():
            if len(records) == 1:
                records[0].save(force_insert=True)
            else:
                AttendanceRecord.objects.bulk_create(records)
    except IntegrityError as exc:
        raise DuplicateAttendance(message) from exc


def enrolled_roster(
    *,
    program,
    level: int,
    academic_year,
    student_ids: Iterable[int] | None = None,
    module=None,
    group_label: str | None = None,
    session=None,
) -> list[dict]:
    """Inscrits P1 du groupe, plus les etudiants en dette du module (RG-21).

    ``group_label`` (le sous-groupe de la seance M1 liee, ou ``None`` si
    inconnu/non lie) filtre les dettes : une dette sans sous-groupe
    (``""``) concerne toute la promotion, une dette avec sous-groupe ne
    concerne que ce sous-groupe. ``session`` (la ``ScheduleSession`` M1
    liee, ou ``None``) permet d'appliquer le choix RG-21 : un etudiant en
    dette qui a choisi de suivre sa cohorte d'origine sur ce creneau est
    exclu du roster de la dette, et un etudiant de la cohorte d'origine qui
    a choisi de suivre la dette sur ce creneau est exclu de son roster
    d'origine.
    """
    queryset = StudentEnrollment.objects.filter(
        program=program,
        academic_year=academic_year,
        level=level,
        status=StudentEnrollment.Status.ACTIVE,
    ).select_related("student")
    if student_ids:
        queryset = queryset.filter(student_id__in=list(student_ids))
    entries = {
        enrollment.student_id: {
            "id": enrollment.student_id,
            "matricule": enrollment.student.matricule,
            "name": enrollment.student.nom_complet,
        }
        for enrollment in queryset
    }

    if session is not None:
        for student_id in _debt_choices_students_skipping(session):
            entries.pop(student_id, None)

    if module is not None:
        debts = DebtEnrollment.objects.filter(
            module=module, academic_year=academic_year, student__is_active=True
        ).select_related("student")
        if group_label is not None:
            debts = debts.filter(group_label__in=(["", group_label] if group_label else [""]))
        if student_ids:
            debts = debts.filter(student_id__in=list(student_ids))
        for debt in debts:
            if session is not None and not _debt_choices_is_attending(debt, session):
                # Exclu meme s'il etait deja present via l'inscription P1 de
                # base : un debiteur de CE module qui a choisi sa cohorte
                # d'origine sur ce creneau ne suit pas cette seance, qu'il
                # appartienne par ailleurs au meme (parcours, niveau) ou non.
                entries.pop(debt.student_id, None)
                continue
            entries.setdefault(
                debt.student_id,
                {
                    "id": debt.student_id,
                    "matricule": debt.student.matricule,
                    "name": debt.student.nom_complet,
                },
            )
    return [entries[pk] for pk in sorted(entries, key=lambda pk: (entries[pk]["name"] or "").lower())]


def _debt_choices_students_skipping(session) -> set[int]:
    """RG-21 : etudiants en dette qui sautent ``session`` (leur cohorte
    d'origine) ce creneau-la. P3 ne depend pas de M1 a l'import : import tardif."""
    try:
        from schedule.debt_choices.services import students_skipping
    except ImportError:
        return set()
    return students_skipping(session)


def _debt_choices_is_attending(debt, session) -> bool:
    try:
        from schedule.debt_choices.services import is_attending
    except ImportError:
        return True
    return is_attending(debt, session)


def normalized_roster(entries: Iterable[Any] | None) -> list[dict]:
    """Normalise un instantane d'inscrits (ids numeriques, matricule, nom)."""
    normalized: dict[int, dict] = {}
    for entry in entries or []:
        if isinstance(entry, dict):
            raw_id = entry.get("id", entry.get("student_id"))
            matricule = entry.get("matricule", "")
            name = entry.get("name", entry.get("full_name", ""))
        else:
            raw_id = getattr(entry, "id", None)
            matricule = getattr(entry, "matricule", "")
            name = getattr(entry, "nom_complet", getattr(entry, "name", ""))
        try:
            student_id = int(raw_id)
        except (TypeError, ValueError):
            raise ValidationError(
                {"roster": ["Chaque etudiant doit avoir un identifiant numerique."]}
            )
        normalized[student_id] = {
            "id": student_id,
            "matricule": str(matricule or "").strip(),
            "name": str(name or "").strip(),
        }
    return list(normalized.values())


def ensure_module_teacher(user, module, academic_year) -> None:
    """Verifie l'affectation P1 de l'enseignant au module pour l'annee."""
    if getattr(user, "is_superuser", False) or has_role(user, Role.N3):
        return
    assigned = TeachingAssignment.objects.filter(
        teacher=user, module=module, academic_year=academic_year
    ).exists()
    if not assigned:
        raise PermissionDenied(
            "Vous n'etes pas affecte a ce module pour cette annee academique."
        )


def ensure_owner(session: AttendanceSession, user) -> None:
    """Seul l'enseignant de la feuille (ou l'autorite N3) peut la gerer."""
    if session.teacher_id == getattr(user, "pk", None):
        return
    if getattr(user, "is_superuser", False) or has_role(user, Role.N3):
        return
    raise PermissionDenied(
        "Seul l'enseignant de la seance peut gerer cette feuille de presence."
    )


def _slot_bounds(slot: str) -> tuple[time, time] | None:
    """Horaires (debut, fin) d'un creneau ``08:00-09:30 [G1]``, sinon None."""
    head = str(slot or "").strip().split(" ")[0]
    try:
        start_raw, end_raw = head.split("-", 1)
        start, end = time.fromisoformat(start_raw), time.fromisoformat(end_raw)
    except (TypeError, ValueError):
        return None
    if start >= end:
        return None
    return start, end


def scheduled_start(*, session_date, slot: str = "", timetable_session=None) -> datetime | None:
    """Debut planifie de la seance (RG-09), ou None si aucun horaire fiable.

    La seance de l'emploi du temps liee (``timetable_session_id``) fait foi.
    A defaut, le creneau n'est retenu que s'il porte un horaire explicite
    (``08:00-09:30``), tel que produit par M1. Une feuille libre (creneau
    arbitraire) n'a pas d'horaire planifie : la fenetre RG-09 ne s'y applique
    pas, seule une seance planifiee pouvant commencer a une heure donnee.
    """
    if timetable_session is not None:
        day, clock = timetable_session.date, timetable_session.start_time
    else:
        bounds = _slot_bounds(slot)
        if bounds is None:
            return None
        day, clock = session_date, bounds[0]
    if day is None or clock is None:
        return None
    return timezone.make_aware(
        datetime.combine(day, clock), timezone.get_current_timezone()
    )


def ensure_attendance_window(start_at: datetime | None, *, now=None) -> None:
    """RG-09 : ouverture et scan uniquement dans [debut, debut + 15 min]."""
    if start_at is None:
        return
    moment = now or timezone.now()
    deadline = start_at + ATTENDANCE_WINDOW
    if moment < start_at:
        raise AttendanceWindowClosed(
            "La seance n'a pas encore commence (debut a "
            f"{timezone.localtime(start_at):%H:%M})."
        )
    if moment > deadline:
        raise AttendanceWindowClosed(
            f"Le delai de {ATTENDANCE_WINDOW_MINUTES} minutes apres le debut "
            "de la seance est depasse."
        )


def _linked_timetable_session(session: AttendanceSession):
    """Seance M1 liee a la feuille (aucune dependance d'import vers M1)."""
    if not session.timetable_session_id:
        return None
    try:
        model = apps.get_model("schedule", "ScheduleSession")
    except LookupError:
        return None
    return model.objects.filter(pk=session.timetable_session_id).first()


def _ensure_not_declared_absent(session: AttendanceSession) -> None:
    """Bloque la generation du QR si le compteur no-show a deja conclu a
    l'absence de l'enseignant (statut encore ouvert, non regularise)."""
    timetable_session = _linked_timetable_session(session)
    if timetable_session is None:
        return
    try:
        model = apps.get_model("schedule", "TeacherAbsence")
    except LookupError:
        return
    blocking = model.objects.filter(
        session=timetable_session, status__in=("DECLARED", "PRESUMED")
    ).exists()
    if blocking:
        raise TeacherDeclaredAbsent()


def _resolve_timetable_session(
    timetable_session_id: int,
    *,
    module,
    program,
    level: int,
    academic_year,
    session_date,
    teacher,
):
    """Valide la seance M1 liee a la feuille et renvoie son type (RG-11).

    P3 ne depend pas de M1 a l'import : le modele est resolu via ``apps.get_model``.
    Une seance inexistante, annulee ou portant sur un autre groupe est refusee
    cote serveur (le frontend ne peut pas imposer un lien arbitraire).
    """
    try:
        model = apps.get_model("schedule", "ScheduleSession")
    except LookupError:
        raise ValidationError(
            {"timetable_session_id": ["Le module emploi du temps n'est pas disponible."]}
        )
    linked = model.objects.filter(pk=timetable_session_id).first()
    if linked is None:
        raise ValidationError(
            {"timetable_session_id": ["Seance d'emploi du temps introuvable."]}
        )
    if linked.status == "CANCELLED":
        raise ValidationError(
            {"timetable_session_id": ["Cette seance est annulee dans l'emploi du temps."]}
        )
    expected = {
        "module_id": module.pk,
        "program_id": program.pk,
        "level": level,
        "academic_year_id": academic_year.pk,
        "date": session_date,
        "teacher_id": teacher.pk,
    }
    for field, value in expected.items():
        if getattr(linked, field) != value:
            raise ValidationError(
                {
                    "timetable_session_id": [
                        "La seance liee ne correspond pas a cette feuille "
                        "(module, groupe, date ou enseignant different)."
                    ]
                }
            )
    return linked


@transaction.atomic
def open_session(
    *,
    teacher,
    module,
    program,
    level: int = 1,
    academic_year=None,
    slot: str = "",
    session_date=None,
    method: str = AttendanceMethod.MANUAL,
    student_ids: Iterable[int] | None = None,
    timetable_session_id: int | None = None,
    session_type: str = "",
) -> AttendanceSession:
    """Ouvre (ou retrouve) la feuille de presence du creneau."""
    if academic_year is None:
        academic_year = current_academic_year()
    if academic_year is None:
        raise ValidationError(
            {
                "academic_year": [
                    "Aucune annee academique n'est definie dans la structure academique."
                ]
            }
        )
    if not getattr(module, "is_active", True):
        raise ValidationError({"module": ["Ce module est desactive."]})
    ensure_module_teacher(teacher, module, academic_year)

    effective_date = session_date or timezone.localdate()
    effective_type = str(session_type or "").strip().upper()
    linked = None
    if timetable_session_id is not None:
        linked = _resolve_timetable_session(
            timetable_session_id,
            module=module,
            program=program,
            level=level,
            academic_year=academic_year,
            session_date=effective_date,
            teacher=teacher,
        )
        effective_type = linked.session_type

    roster = enrolled_roster(
        program=program,
        level=level,
        academic_year=academic_year,
        student_ids=student_ids,
        module=module,
        group_label=linked.group_label if linked else None,
        session=linked,
    )
    if not roster:
        raise ValidationError(
            {
                "roster": [
                    "Aucun etudiant inscrit pour ce parcours, ce niveau et cette annee."
                ]
            }
        )

    identity = {
        "module": module,
        "program": program,
        "level": level,
        "academic_year": academic_year,
        "session_date": effective_date,
        "slot": str(slot or "")[:32],
    }
    session = AttendanceSession.objects.filter(**identity).first()
    if session is not None:
        ensure_owner(session, teacher)
        return session

    # RG-09 : une feuille ne s'ouvre qu'a partir du debut planifie et jusqu'a
    # 15 minutes apres (borne incluse). Retrouver une feuille deja ouverte
    # reste possible : ce n'est pas une ouverture.
    ensure_attendance_window(
        scheduled_start(
            session_date=effective_date,
            slot=identity["slot"],
            timetable_session=linked,
        )
    )
    try:
        # Point de sauvegarde : deux ouvertures simultanees du meme creneau ne
        # doivent pas produire une erreur 500 (contrainte unique du creneau).
        with transaction.atomic():
            session = AttendanceSession.objects.create(
                **identity,
                timetable_session_id=timetable_session_id,
                session_type=effective_type,
                teacher=teacher,
                method=(
                    method
                    if method in (AttendanceMethod.MANUAL, AttendanceMethod.QR)
                    else AttendanceMethod.MANUAL
                ),
                roster=normalized_roster(roster),
            )
    except IntegrityError:
        session = AttendanceSession.objects.filter(**identity).first()
        if session is None:  # pragma: no cover - contrainte violee puis ligne supprimee
            raise
        ensure_owner(session, teacher)
        return session
    log(
        teacher,
        "SESSION_OPENED",
        target=session,
        module_id=module.pk,
        program_id=program.pk,
        level=level,
    )
    return session


def _resolve_entry(session: AttendanceSession, *, matricule=None, student_id=None) -> dict:
    if not session.is_open:
        raise SessionClosed()
    entry = session.roster_entry(student_id=student_id, matricule=matricule)
    if entry is None:
        raise NotInGroup()
    return entry


@transaction.atomic
def mark(
    session: AttendanceSession,
    actor,
    *,
    matricule: str | None = None,
    student_id: int | None = None,
    status: str = AttendanceStatus.PRESENT,
    method: str = AttendanceMethod.MANUAL,
    request=None,
) -> AttendanceRecord:
    """Enregistre une presence/absence (M1) ou un scan QR (M2)."""
    ensure_owner(session, actor)
    if status not in VALID_STATUSES:
        raise ValidationError({"status": ["Valeur attendue : PRESENT ou ABSENT."]})
    _lock(session)
    entry = _resolve_entry(session, matricule=matricule, student_id=student_id)

    if AttendanceRecord.objects.filter(
        attendance_session=session, student_id=entry["id"]
    ).exists():
        raise DuplicateAttendance()

    record = _new_record(session, entry, status, method, actor)
    _insert_records([record])
    # P-05 : une absence enregistree met a jour le taux et peut declencher
    # l'alerte de seuil (etudiant + departement) sans attendre la cloture.
    counter = recalculate(record.student_id, session.module_id)
    evaluate(counter)
    log(
        actor,
        "ATTENDANCE_MARKED",
        target=record,
        request=request,
        status=status,
        method=method,
        session_id=session.pk,
    )
    return record


@transaction.atomic
def bulk_mark(
    session: AttendanceSession,
    actor,
    entries: Iterable[dict],
    *,
    method: str = AttendanceMethod.MANUAL,
    request=None,
) -> dict:
    """Validation groupee : tous les etudiants doivent appartenir au groupe."""
    ensure_owner(session, actor)
    _lock(session)
    if not session.is_open:
        raise SessionClosed()
    entries = list(entries or [])
    if not entries:
        raise ValidationError({"records": ["Aucune presence a enregistrer."]})

    resolved: list[tuple[dict, str]] = []
    unknown: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValidationError({"records": ["Format attendu : liste d'objets."]})
        status = str(entry.get("status", AttendanceStatus.PRESENT)).upper()
        if status not in VALID_STATUSES:
            raise ValidationError({"records": ["Statut invalide : PRESENT ou ABSENT attendu."]})
        roster_entry = session.roster_entry(
            student_id=entry.get("student_id"), matricule=entry.get("matricule")
        )
        if roster_entry is None:
            unknown.append(str(entry.get("matricule") or entry.get("student_id")))
            continue
        resolved.append((roster_entry, status))

    if unknown:
        raise NotInGroup(
            f"Etudiant(s) hors groupe : {', '.join(unknown)}. "
            "Aucune presence n'a ete enregistree."
        )

    existing = set(
        AttendanceRecord.objects.filter(attendance_session=session).values_list(
            "student_id", flat=True
        )
    )
    created: list[AttendanceRecord] = []
    duplicates: list[str] = []
    for roster_entry, status in resolved:
        if roster_entry["id"] in existing:
            duplicates.append(roster_entry.get("matricule") or str(roster_entry["id"]))
            continue
        created.append(_new_record(session, roster_entry, status, method, actor))
        existing.add(roster_entry["id"])
    _insert_records(created)

    # P-05 : chaque absence enregistree reevalue le seuil de l'etudiant concerne.
    for record in created:
        if record.status == AttendanceStatus.ABSENT:
            evaluate(recalculate(record.student_id, session.module_id))

    log(
        actor,
        "ATTENDANCE_BULK_MARKED",
        target=session,
        request=request,
        created=len(created),
        duplicates=duplicates,
    )
    return {
        "created": len(created),
        "duplicates": duplicates,
        "present": sum(1 for record in created if record.status == AttendanceStatus.PRESENT),
        "absent": sum(1 for record in created if record.status == AttendanceStatus.ABSENT),
    }


def roster_status(session: AttendanceSession) -> list[dict]:
    """Liste du groupe avec l'etat de presence deja enregistre."""
    records = {
        record.student_id: record for record in session.records.all().select_related("justification")
    }
    payload = []
    for entry in session.roster or []:
        record = records.get(entry.get("id"))
        payload.append(
            {
                "student_id": entry.get("id"),
                "matricule": entry.get("matricule", ""),
                "name": entry.get("name", ""),
                "status": record.status if record else None,
                "method": record.method if record else None,
                "record_id": record.pk if record else None,
                "absence_state": record.absence_state if record else None,
                "registered": record is not None,
            }
        )
    return payload


def search_students(session: AttendanceSession, query: str) -> list[dict]:
    """Recherche par matricule ou nom, restreinte au groupe de la seance."""
    needle = (query or "").strip().lower()
    if not needle:
        return []
    return [
        item
        for item in roster_status(session)
        if needle in str(item["matricule"]).lower() or needle in str(item["name"]).lower()
    ]


@transaction.atomic
def close_session(
    session: AttendanceSession, actor, *, request=None, mark_missing_absent: bool = True
) -> dict:
    """Cloture la feuille : recalcule les compteurs, alertes et synchronisation."""
    ensure_owner(session, actor)
    _lock(session)
    if not session.is_open:
        return {"already_closed": True, "created_absent": 0}

    marked = set(
        AttendanceRecord.objects.filter(attendance_session=session).values_list(
            "student_id", flat=True
        )
    )
    missing: list[AttendanceRecord] = []
    if mark_missing_absent:
        missing = [
            _new_record(session, entry, AttendanceStatus.ABSENT, session.method, actor)
            for entry in session.roster or []
            if entry.get("id") not in marked
        ]
        _insert_records(missing)
    created_absent = len(missing)

    now = timezone.now()
    session.status = SessionStatus.CLOSED
    session.closed_at = now
    session.qr_closed_at = session.qr_closed_at or now
    session.save(update_fields=["status", "closed_at", "qr_closed_at", "updated_at"])

    # Seuls les etudiants de cette feuille voient leurs compteurs changer.
    counters = recalculate_students(
        marked | {record.student_id for record in missing}, session.module_id
    )
    alerts = evaluate_many(counters)
    queued = enqueue_session(session)

    log(
        actor,
        "SESSION_CLOSED",
        target=session,
        request=request,
        created_absent=created_absent,
        alerts=len(alerts),
        progres_queued=queued,
    )
    return {
        "already_closed": False,
        "created_absent": created_absent,
        "counters": len(counters),
        "alerts": len(alerts),
        "progres_queued": queued,
    }


@transaction.atomic
def start_qr(session: AttendanceSession, actor, *, request=None) -> AttendanceSession:
    ensure_owner(session, actor)
    _lock(session)
    if not session.is_open:
        raise SessionClosed()
    _ensure_not_declared_absent(session)
    if not session.qr_secret or session.qr_closed_at is not None:
        session.qr_secret = qr.new_secret()
        session.qr_started_at = timezone.now()
        session.qr_closed_at = None
    session.method = AttendanceMethod.QR
    session.save(
        update_fields=["qr_secret", "qr_started_at", "qr_closed_at", "method", "updated_at"]
    )
    log(actor, "QR_STARTED", target=session, request=request)
    return session


def qr_payload(session: AttendanceSession) -> dict:
    if not session.qr_active:
        raise QrNotStarted()
    state = qr.token_state(session)
    svg = qr.qr_svg(state["token"])
    state.update(
        {
            "session_id": session.pk,
            "registered": session.records.count(),
            "svg": svg,
            "data_url": (
                "data:image/svg+xml;base64,"
                + base64.b64encode(svg.encode("utf-8")).decode("ascii")
                if svg
                else None
            ),
            "module_label": session.module_label,
            "group_label": session.group_label,
            "rotation_seconds": state.get("rotation_seconds"),
        }
    )
    return state


@transaction.atomic
def close_qr(session: AttendanceSession, actor, *, request=None) -> AttendanceSession:
    ensure_owner(session, actor)
    _lock(session)
    if session.qr_closed_at is None:
        session.qr_closed_at = timezone.now()
        session.save(update_fields=["qr_closed_at", "updated_at"])
    log(actor, "QR_CLOSED", target=session, request=request)
    return session


def _check_scan_rate(user_id: int) -> None:
    from django.conf import settings

    limit = int(getattr(settings, "ATTENDANCE_QR_SCAN_LIMIT", 60) or 60)
    key = f"attendance:qr:attempts:{user_id}"
    if cache.add(key, 1, timeout=60):
        return
    try:
        count = cache.incr(key)
    except ValueError:  # pragma: no cover - cle expiree entre les deux appels
        cache.set(key, 1, timeout=60)
        return
    if count > limit:
        raise PermissionDenied("Trop de tentatives de scan. Merci de patienter une minute.")


def _enforce_student_membership(session: AttendanceSession, student) -> None:
    """L'etudiant doit figurer dans le groupe (inscription P1 figee)."""
    if int(student.pk) not in session.roster_ids:
        raise NotInGroup("Vous n'etes pas inscrit au groupe de cette seance.")


@transaction.atomic
def scan_qr(student, token: str, *, request=None) -> dict:
    """Enregistre la presence de l'etudiant authentifie a partir du jeton QR."""
    _check_scan_rate(int(student.pk))

    raw_session_id = (token or "").split(".")[0] if token else ""
    try:
        session_id = int(raw_session_id)
    except (TypeError, ValueError):
        raise InvalidQrToken("QR code invalide.")
    session = AttendanceSession.objects.select_for_update().filter(pk=session_id).first()
    if session is None:
        raise InvalidQrToken("QR code invalide.")
    if not session.is_open:
        raise SessionClosed("La seance est fermee.")
    if session.qr_closed_at is not None or not session.qr_secret:
        raise QrNotStarted()

    verified, reason = qr.verify_token(session, token)
    if not verified:
        detail = (
            "QR code expire, merci de scanner le code affiche."
            if reason == "EXPIRED"
            else "QR code invalide."
        )
        raise InvalidQrToken(detail)

    # L'appartenance au groupe est verifiee avant la fenetre RG-09 : un
    # etudiant hors groupe recoit toujours 403, quelle que soit l'heure, et un
    # jeton invalide reste un 400 (aucun 409 trompeur).
    _enforce_student_membership(session, student)

    # RG-09 : un scan n'est accepte que dans la fenetre de 15 minutes suivant
    # le debut planifie, meme si le jeton QR est encore valide.
    ensure_attendance_window(
        scheduled_start(
            session_date=session.session_date,
            slot=session.slot,
            timetable_session=_linked_timetable_session(session),
        )
    )

    if AttendanceRecord.objects.filter(attendance_session=session, student=student).exists():
        raise DuplicateAttendance("Votre presence est deja enregistree pour cette seance.")

    entry = session.roster_entry(student_id=student.pk) or {"id": student.pk}
    record = _new_record(session, entry, AttendanceStatus.PRESENT, AttendanceMethod.QR, student)
    _insert_records(
        [record], message="Votre presence est deja enregistree pour cette seance."
    )
    log(student, "ATTENDANCE_QR_SCANNED", target=record, request=request, session_id=session.pk)
    return {
        "record_id": record.pk,
        "status": record.status,
        "method": record.method,
        "marked_at": record.marked_at,
        "registered": session.records.count(),
        "module_label": session.module_label,
        "group_label": session.group_label,
    }


@transaction.atomic
def set_status(
    session: AttendanceSession,
    actor,
    *,
    matricule: str | None = None,
    student_id: int | None = None,
    status: str = AttendanceStatus.PRESENT,
    request=None,
) -> AttendanceRecord:
    """Bascule manuelle Present / Absent de l'appel du groupe (mobile A2).

    Contrairement a ``mark``, un enregistrement deja present est mis a jour
    au lieu de produire un 409 : l'enseignant corrige un pointage pendant
    l'appel. Les compteurs et alertes sont recalcules a chaque changement.
    """
    ensure_owner(session, actor)
    normalized = str(status or "").upper()
    if normalized not in VALID_STATUSES:
        raise ValidationError({"status": ["Valeur attendue : PRESENT ou ABSENT."]})
    _lock(session)
    entry = _resolve_entry(session, matricule=matricule, student_id=student_id)
    record = AttendanceRecord.objects.filter(
        attendance_session=session, student_id=entry["id"]
    ).first()

    if record is None:
        record = _new_record(
            session, entry, normalized, AttendanceMethod.MANUAL, actor
        )
        _insert_records([record])
    elif record.status != normalized:
        record.status = normalized
        record.absence_state = (
            AbsenceState.NONE
            if normalized == AttendanceStatus.PRESENT
            else AbsenceState.UNJUSTIFIED
        )
        record.marked_by = actor if getattr(actor, "is_authenticated", False) else None
        record.marked_at = timezone.now()
        record.save(
            update_fields=[
                "status",
                "absence_state",
                "marked_by",
                "marked_at",
                "updated_at",
            ]
        )

    counter = recalculate(record.student_id, session.module_id)
    evaluate(counter)
    log(
        actor,
        "ATTENDANCE_TOGGLED",
        target=record,
        request=request,
        status=normalized,
        session_id=session.pk,
    )
    return record
