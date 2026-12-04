"""M1 — timetable: conflict detection, R13 availability, lock/publish."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..audit import log, notify
from ..database import get_db
from ..mocks import r13_room_availability
from ..models import AuditLog, Module, Room, Seance, Timeslot, User
from ..schemas import SeanceCreate, SeanceStatusUpdate
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/timetable", tags=["M1 — Emploi du temps"])

TEACHING_ROLES = ("A2", "N1", "N3")
MANAGER_ROLES = ("N1", "N3")


def _seance_query(db: Session):
    return (
        db.query(Seance, Module, Room, Timeslot, User)
        .join(Module, Seance.module_id == Module.id)
        .join(Room, Seance.room_id == Room.id)
        .join(Timeslot, Seance.timeslot_id == Timeslot.id)
        .join(User, Seance.teacher_id == User.id)
    )


def serialize(row) -> dict:
    seance, module, room, slot, teacher = row
    return {
        "id": seance.id,
        "status": seance.status,
        "module": {
            "id": module.id,
            "code": module.code,
            "name": module.name,
            "program_id": module.program_id,
            "group": module.group_name,
        },
        "room": {
            "id": room.id,
            "code": room.code,
            "name": room.name,
            "capacity": room.capacity,
        },
        "teacher": {
            "id": teacher.id,
            "full_name": teacher.full_name,
            "matricule": teacher.matricule,
        },
        "timeslot": {
            "id": slot.id,
            "day": slot.day,
            "start_time": slot.start_time,
            "end_time": slot.end_time,
        },
        "created_at": seance.created_at,
    }


def detect_conflicts(
    db: Session,
    *,
    timeslot_id: int,
    room_id: int,
    teacher_id: int,
    program_id: int,
    group_name: str,
    exclude_id: int | None = None,
) -> list[dict]:
    query = (
        db.query(Seance, Module)
        .join(Module, Seance.module_id == Module.id)
        .filter(Seance.timeslot_id == timeslot_id)
    )
    if exclude_id is not None:
        query = query.filter(Seance.id != exclude_id)

    conflicts: list[dict] = []
    for other, module in query.all():
        if other.room_id == room_id:
            conflicts.append(
                {
                    "seance_id": other.id,
                    "reason": "room",
                    "message": "Salle déjà occupée sur ce créneau.",
                }
            )
        if other.teacher_id == teacher_id:
            conflicts.append(
                {
                    "seance_id": other.id,
                    "reason": "teacher",
                    "message": "Enseignant déjà en cours sur ce créneau.",
                }
            )
        if module.program_id == program_id and module.group_name == group_name:
            conflicts.append(
                {
                    "seance_id": other.id,
                    "reason": "cohort",
                    "message": "Groupe déjà en cours sur ce créneau.",
                }
            )
    return conflicts


@router.get("")
def list_seances(
    program_id: int | None = None,
    group_name: str | None = None,
    seance_status: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = _seance_query(db)
    if program_id is not None:
        query = query.filter(Module.program_id == program_id)
    if group_name:
        query = query.filter(Module.group_name == group_name)
    if seance_status:
        query = query.filter(Seance.status == seance_status)
    rows = query.order_by(Timeslot.day, Timeslot.start_time).all()
    return {"count": len(rows), "results": [serialize(row) for row in rows]}


@router.get("/rooms")
def list_rooms(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    rooms = db.query(Room).order_by(Room.code).all()
    return [
        {
            "id": room.id,
            "code": room.code,
            "name": room.name,
            "capacity": room.capacity,
            "building": room.building,
        }
        for room in rooms
    ]


@router.get("/timeslots")
def list_timeslots(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    slots = db.query(Timeslot).order_by(Timeslot.day, Timeslot.start_time).all()
    return [
        {
            "id": slot.id,
            "day": slot.day,
            "start_time": slot.start_time,
            "end_time": slot.end_time,
        }
        for slot in slots
    ]


@router.post("/seances", status_code=status.HTTP_201_CREATED)
def create_seance(
    payload: SeanceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*TEACHING_ROLES)),
):
    module = db.get(Module, payload.module_id)
    room = db.get(Room, payload.room_id)
    slot = db.get(Timeslot, payload.timeslot_id)
    if module is None or room is None or slot is None:
        raise HTTPException(status_code=404, detail="Module, salle ou créneau introuvable.")

    if payload.teacher_id is not None and payload.teacher_id != user.id:
        if user.role not in MANAGER_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Seul N1/N3 peut planifier pour un autre enseignant.",
            )
    teacher = db.get(User, payload.teacher_id or user.id)
    if teacher is None or teacher.role not in TEACHING_ROLES:
        raise HTTPException(status_code=400, detail="Enseignant invalide.")

    availability = r13_room_availability(
        room.code, slot.day, slot.start_time, slot.end_time
    )
    if not availability["available"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "r13_unavailable", **availability},
        )

    conflicts = detect_conflicts(
        db,
        timeslot_id=slot.id,
        room_id=room.id,
        teacher_id=teacher.id,
        program_id=module.program_id,
        group_name=module.group_name,
    )
    if conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "conflict", "conflicts": conflicts},
        )

    seance = Seance(
        module_id=module.id,
        room_id=room.id,
        teacher_id=teacher.id,
        timeslot_id=slot.id,
        status="draft",
        created_by=user.id,
    )
    db.add(seance)
    log(
        db,
        actor_id=user.id,
        action="timetable.seance_created",
        target=f"seance:{module.code}",
        details={"room": room.code, "slot": slot.id},
    )
    if teacher.id != user.id:
        notify(
            db,
            user_id=teacher.id,
            title="Nouvelle séance planifiée",
            body=f"{module.code} en {room.code}.",
        )
    db.commit()
    db.refresh(seance)
    row = _seance_query(db).filter(Seance.id == seance.id).one()
    return serialize(row)


@router.post("/seances/{seance_id}/status")
def update_seance_status(
    seance_id: int,
    payload: SeanceStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*MANAGER_ROLES)),
):
    seance = db.get(Seance, seance_id)
    if seance is None:
        raise HTTPException(status_code=404, detail="Séance introuvable.")
    if seance.status == payload.status:
        return {"id": seance.id, "status": seance.status}

    allowed = {
        ("draft", "locked"),
        ("draft", "published"),
        ("locked", "published"),
    }
    if (seance.status, payload.status) not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Transition {seance.status} → {payload.status} interdite.",
        )

    if payload.status == "published":
        module = db.get(Module, seance.module_id)
        conflicts = detect_conflicts(
            db,
            timeslot_id=seance.timeslot_id,
            room_id=seance.room_id,
            teacher_id=seance.teacher_id,
            program_id=module.program_id,
            group_name=module.group_name,
            exclude_id=seance.id,
        )
        if conflicts:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "conflict", "conflicts": conflicts},
            )

    seance.status = payload.status
    log(
        db,
        actor_id=user.id,
        action="timetable.seance_status",
        target=f"seance:{seance.id}",
        details={"status": payload.status},
    )
    notify(
        db,
        user_id=seance.teacher_id,
        title=f"Emploi du temps — {payload.status}",
        body=f"La séance {seance.id} est désormais {payload.status}.",
    )
    db.commit()
    row = _seance_query(db).filter(Seance.id == seance.id).one()
    return serialize(row)


@router.get("/conflicts")
def list_conflicts(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*MANAGER_ROLES)),
):
    seen: set[tuple[int, int, str]] = set()
    conflicts: list[dict] = []
    for seance, module in (
        db.query(Seance, Module)
        .join(Module, Seance.module_id == Module.id)
        .all()
    ):
        for item in detect_conflicts(
            db,
            timeslot_id=seance.timeslot_id,
            room_id=seance.room_id,
            teacher_id=seance.teacher_id,
            program_id=module.program_id,
            group_name=module.group_name,
            exclude_id=seance.id,
        ):
            key = (seance.id, item["seance_id"], item["reason"])
            if key in seen:
                continue
            seen.add(key)
            conflicts.append({"seance_id": seance.id, "module": module.code, **item})
    return {"count": len(conflicts), "conflicts": conflicts}


@router.get("/r13/rooms/{code}/availability")
def r13_availability(
    code: str,
    day: int = Query(ge=0, le=6),
    start_time: str = "08:00",
    end_time: str = "09:30",
    _: User = Depends(get_current_user),
):
    return r13_room_availability(code, day, start_time, end_time)


@router.get("/journal")
def journal(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*MANAGER_ROLES)),
):
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.action.like("timetable.%"))
        .order_by(AuditLog.id.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": row.id,
            "actor_id": row.actor_id,
            "action": row.action,
            "target": row.target,
            "details": row.details,
            "created_at": row.created_at,
        }
        for row in rows
    ]
