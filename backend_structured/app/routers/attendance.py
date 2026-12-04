"""M2 — attendance: roll-call, rotating QR, justifications and alerts."""

from __future__ import annotations

import secrets
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..audit import log
from ..database import get_db
from ..models import (
    AttendanceRecord,
    AttendanceSession,
    Module,
    Seance,
    Student,
    User,
)
from ..schemas import (
    AttendanceBulkMark,
    AttendanceSessionCreate,
    JustificationCreate,
    JustificationDecision,
    QRScanRequest,
)
from ..security import (
    get_current_user,
    qr_state,
    require_roles,
    verify_qr,
)

router = APIRouter(prefix="/attendance", tags=["M2 — Présences"])

STAFF_ROLES = ("A2", "N1", "N3")


def _module_for_seance(db: Session, seance: Seance) -> Module:
    module = db.get(Module, seance.module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Module introuvable.")
    return module


def _roster_students(db: Session, module: Module) -> list[Student]:
    return (
        db.query(Student)
        .filter(
            Student.program_id == module.program_id,
            Student.group_name == module.group_name,
        )
        .order_by(Student.last_name, Student.first_name)
        .all()
    )


def _student_for_user(db: Session, user: User) -> Student | None:
    return (
        db.query(Student)
        .filter(
            (Student.user_id == user.id) | (Student.matricule == user.matricule)
        )
        .first()
    )


def _get_session(db: Session, session_id: int) -> AttendanceSession:
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Feuille de présence introuvable.")
    return session


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def open_session(
    payload: AttendanceSessionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    seance = db.get(Seance, payload.seance_id)
    if seance is None:
        raise HTTPException(status_code=404, detail="Séance introuvable.")
    module = _module_for_seance(db, seance)
    session_date = payload.date or date.today()

    existing = (
        db.query(AttendanceSession)
        .filter(
            AttendanceSession.seance_id == seance.id,
            AttendanceSession.date == session_date,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Une feuille existe déjà pour cette séance le {session_date}.",
        )

    students = _roster_students(db, module)
    if not students:
        raise HTTPException(status_code=400, detail="Aucun étudiant inscrit à ce groupe.")

    session = AttendanceSession(
        seance_id=seance.id,
        date=session_date,
        status="open",
        opened_by=user.id,
    )
    db.add(session)
    db.flush()
    for student in students:
        db.add(
            AttendanceRecord(
                session_id=session.id,
                student_id=student.id,
                status="absent",
                method="manual",
            )
        )
    log(
        db,
        actor_id=user.id,
        action="attendance.session_opened",
        target=f"session:{session.id}",
        details={"seance_id": seance.id, "date": str(session_date)},
    )
    db.commit()
    db.refresh(session)
    return {
        "id": session.id,
        "seance_id": session.seance_id,
        "module": module.code,
        "date": session.date,
        "status": session.status,
        "roster_size": len(students),
    }


@router.get("/sessions/{session_id}/roster")
def roster(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*STAFF_ROLES)),
):
    session = _get_session(db, session_id)
    rows = (
        db.query(AttendanceRecord, Student)
        .join(Student, AttendanceRecord.student_id == Student.id)
        .filter(AttendanceRecord.session_id == session.id)
        .order_by(Student.last_name, Student.first_name)
        .all()
    )
    return {
        "session_id": session.id,
        "status": session.status,
        "date": session.date,
        "records": [
            {
                "record_id": record.id,
                "student_id": student.id,
                "matricule": student.matricule,
                "name": f"{student.first_name} {student.last_name}",
                "status": record.status,
                "method": record.method,
                "justification": record.justification,
            }
            for record, student in rows
        ],
    }


@router.post("/sessions/{session_id}/records")
def mark_records(
    session_id: int,
    payload: AttendanceBulkMark,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    session = _get_session(db, session_id)
    if session.status != "open":
        raise HTTPException(status_code=409, detail="Feuille clôturée.")

    updated = 0
    now = datetime.now(timezone.utc)
    for item in payload.records:
        record = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.session_id == session.id,
                AttendanceRecord.student_id == item.student_id,
            )
            .first()
        )
        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"Étudiant {item.student_id} absent de cette feuille.",
            )
        record.status = item.status
        record.method = "manual"
        record.marked_at = now
        updated += 1
    log(
        db,
        actor_id=user.id,
        action="attendance.marked",
        target=f"session:{session.id}",
        details={"records": updated},
    )
    db.commit()
    return {"session_id": session.id, "updated": updated}


@router.post("/sessions/{session_id}/close")
def close_session(
    session_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    session = _get_session(db, session_id)
    session.status = "closed"
    log(
        db,
        actor_id=user.id,
        action="attendance.session_closed",
        target=f"session:{session.id}",
    )
    db.commit()
    return {"id": session.id, "status": session.status}


@router.post("/sessions/{session_id}/qr/start")
def start_qr(
    session_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    session = _get_session(db, session_id)
    if session.status != "open":
        raise HTTPException(status_code=409, detail="Feuille clôturée.")
    session.qr_secret = secrets.token_hex(20)
    log(
        db,
        actor_id=user.id,
        action="attendance.qr_started",
        target=f"session:{session.id}",
    )
    db.commit()
    return qr_state(session)


@router.get("/sessions/{session_id}/qr")
def get_qr(
    session_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*STAFF_ROLES)),
):
    session = _get_session(db, session_id)
    if not session.qr_secret:
        raise HTTPException(status_code=409, detail="QR non démarré.")
    return qr_state(session)


@router.post("/qr/scan")
def scan_qr(
    payload: QRScanRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        session_id = int(payload.token.split(".", 1)[0])
    except (AttributeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Jeton QR mal formé.") from exc

    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Feuille introuvable.")
    if session.status != "open":
        raise HTTPException(status_code=409, detail="Feuille clôturée.")

    valid, reason = verify_qr(session, payload.token)
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": reason, "message": "Jeton QR invalide ou expiré."},
        )

    student = _student_for_user(db, user)
    if student is None:
        raise HTTPException(status_code=403, detail="Compte étudiant non rattaché.")
    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student.id,
        )
        .first()
    )
    if record is None:
        raise HTTPException(status_code=403, detail="Étudiant hors du groupe de la séance.")

    if record.status != "present":
        record.status = "present"
        record.method = "qr"
        record.marked_at = datetime.now(timezone.utc)
        log(
            db,
            actor_id=user.id,
            action="attendance.qr_scan",
            target=f"session:{session.id}",
            details={"student_id": student.id},
        )
        db.commit()
    return {
        "session_id": session.id,
        "student_id": student.id,
        "matricule": student.matricule,
        "status": record.status,
        "method": record.method,
    }


@router.get("/me/absences")
def my_absences(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    student = _student_for_user(db, user)
    if student is None:
        raise HTTPException(status_code=403, detail="Compte étudiant non rattaché.")
    rows = (
        db.query(AttendanceRecord, AttendanceSession, Seance, Module)
        .join(
            AttendanceSession,
            AttendanceRecord.session_id == AttendanceSession.id,
        )
        .join(Seance, AttendanceSession.seance_id == Seance.id)
        .join(Module, Seance.module_id == Module.id)
        .filter(
            AttendanceRecord.student_id == student.id,
            AttendanceRecord.status.in_(("absent", "late", "justified")),
        )
        .order_by(AttendanceSession.date.desc())
        .all()
    )
    return {
        "student": {"id": student.id, "matricule": student.matricule},
        "counts": {
            "absent": sum(1 for r, _, _, _ in rows if r.status == "absent"),
            "late": sum(1 for r, _, _, _ in rows if r.status == "late"),
            "justified": sum(1 for r, _, _, _ in rows if r.status == "justified"),
        },
        "absences": [
            {
                "record_id": record.id,
                "date": session.date,
                "module": module.code,
                "module_name": module.name,
                "status": record.status,
                "justification": record.justification,
            }
            for record, session, _, module in rows
        ],
    }


@router.get("/alerts")
def alerts(
    threshold: int = Query(default=3, ge=1, le=20),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*STAFF_ROLES)),
):
    rows = (
        db.query(
            Student.id.label("student_id"),
            Student.matricule,
            Student.first_name,
            Student.last_name,
            Module.code.label("module_code"),
            func.count(AttendanceRecord.id).label("absences"),
        )
        .join(AttendanceRecord, AttendanceRecord.student_id == Student.id)
        .join(
            AttendanceSession,
            AttendanceRecord.session_id == AttendanceSession.id,
        )
        .join(Seance, AttendanceSession.seance_id == Seance.id)
        .join(Module, Seance.module_id == Module.id)
        .filter(AttendanceRecord.status == "absent")
        .group_by(Student.id, Module.id)
        .having(func.count(AttendanceRecord.id) >= threshold)
        .order_by(func.count(AttendanceRecord.id).desc())
        .all()
    )
    return {
        "threshold": threshold,
        "count": len(rows),
        "alerts": [
            {
                "student_id": row.student_id,
                "matricule": row.matricule,
                "name": f"{row.first_name} {row.last_name}",
                "module": row.module_code,
                "absences": row.absences,
            }
            for row in rows
        ],
    }


@router.post("/records/{record_id}/justification")
def submit_justification(
    record_id: int,
    payload: JustificationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.get(AttendanceRecord, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Absence introuvable.")
    student = _student_for_user(db, user)
    if student is None or record.student_id != student.id:
        raise HTTPException(status_code=403, detail="Absence d'un autre étudiant.")
    if record.status not in ("absent", "late"):
        raise HTTPException(status_code=409, detail="Absence déjà traitée.")
    record.justification = payload.text
    record.status = "justified"
    log(
        db,
        actor_id=user.id,
        action="attendance.justification_submitted",
        target=f"record:{record.id}",
    )
    db.commit()
    return {"record_id": record.id, "status": record.status}


@router.post("/records/{record_id}/decision")
def decide_justification(
    record_id: int,
    payload: JustificationDecision,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    record = db.get(AttendanceRecord, record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Absence introuvable.")
    record.status = "justified" if payload.approved else "absent"
    log(
        db,
        actor_id=user.id,
        action="attendance.justification_decided",
        target=f"record:{record.id}",
        details={"approved": payload.approved},
    )
    db.commit()
    return {"record_id": record.id, "status": record.status}
