"""UBMA demo dataset: 1 faculty, 2 departments, 3 groups of 30, 10 rooms."""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from .audit import log, notify
from .database import Base, SessionLocal, engine
from .models import (
    AttendanceRecord,
    AttendanceSession,
    Department,
    Faculty,
    Module,
    Program,
    Resource,
    ResourceVersion,
    Room,
    Seance,
    Student,
    Timeslot,
    User,
)
from .security import hash_password

PASSWORD = "demo12345"
BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_ROOT = Path(os.getenv("FASTAPI_MEDIA_ROOT", BASE_DIR / "media" / "fastapi"))

FIRST_NAMES = (
    "Amine", "Sarra", "Youssef", "Ines", "Mehdi", "Lina", "Sami", "Nora",
    "Yanis", "Rania", "Karim", "Maya", "Ilyas", "Aya", "Nabil",
)
LAST_NAMES = (
    "Ben Salah", "Trabelsi", "Gharbi", "Mansouri", "Khelifi", "Haddad",
    "Bouzid", "Kaci", "Amrani", "Cherif", "Bensalem", "Meziane", "Saidi",
    "Belaid", "Ouali",
)


def _student_name(index: int) -> tuple[str, str]:
    return FIRST_NAMES[index % len(FIRST_NAMES)], LAST_NAMES[(index // 2) % len(LAST_NAMES)]


def _store_file(filename: str, content: bytes) -> tuple[str, int]:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid4().hex}_{filename}"
    (MEDIA_ROOT / stored_name).write_bytes(content)
    return stored_name, len(content)


def seed_data(db: Session, reset: bool = False) -> dict:
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    if db.query(User).count():
        return {"seeded": False, "reason": "dataset already present"}

    # --- Academic structure ------------------------------------------------
    faculty = Faculty(code="FST", name="Faculté des Sciences et de la Technologie")
    db.add(faculty)
    db.flush()

    info = Department(code="INFO", name="Département Informatique", faculty_id=faculty.id)
    maths = Department(code="MATH", name="Département Mathématiques", faculty_id=faculty.id)
    db.add_all([info, maths])
    db.flush()

    info_l1 = Program(code="INFO-L1", name="Licence Informatique 1", level=1, department_id=info.id)
    math_l1 = Program(code="MATH-L1", name="Licence Mathématiques 1", level=1, department_id=maths.id)
    db.add_all([info_l1, math_l1])
    db.flush()

    # --- Users -------------------------------------------------------------
    password_hash = hash_password(PASSWORD)
    admin = User(
        email="admin@univ.dz", matricule="N3-RECTORAT", full_name="Farid Benali",
        password_hash=password_hash, role="N3", department_id=None,
    )
    head = User(
        email="n1@univ.dz", matricule="N1-INFO", full_name="Amina Trabelsi",
        password_hash=password_hash, role="N1", department_id=info.id,
    )
    teacher = User(
        email="teacher@univ.dz", matricule="ENS-0042", full_name="Amine Cherif",
        password_hash=password_hash, role="A2", department_id=info.id,
    )
    student_user = User(
        email="student@univ.dz", matricule="20250001", full_name="Lina Haddad",
        password_hash=password_hash, role="A1", department_id=info.id,
    )
    support = User(
        email="support@univ.dz", matricule="A3-LOG", full_name="Houda Mansouri",
        password_hash=password_hash, role="A3", department_id=None,
    )
    db.add_all([admin, head, teacher, student_user, support])
    db.flush()

    # --- Students: 3 groups x 30 ------------------------------------------
    groups = (
        (info_l1, "G1", "20250001"),
        (info_l1, "G2", "20250101"),
        (math_l1, "G1", "20240001"),
    )
    students: list[Student] = []
    for program, group_name, first_matricule in groups:
        base = int(first_matricule)
        for index in range(30):
            first_name, last_name = _student_name(index + len(students))
            if program.code == "INFO-L1" and group_name == "G1" and index == 0:
                first_name, last_name = "Lina", "Haddad"
            student = Student(
                matricule=str(base + index),
                first_name=first_name,
                last_name=last_name,
                program_id=program.id,
                group_name=group_name,
                user_id=student_user.id if program.code == "INFO-L1" and group_name == "G1" and index == 0 else None,
            )
            students.append(student)
            db.add(student)
    db.flush()

    # --- Rooms: 10 ---------------------------------------------------------
    rooms = [
        Room(code="AMPHI-A", name="Amphithéâtre A", capacity=300, building="Bâtiment central"),
        Room(code="AMPHI-B", name="Amphithéâtre B", capacity=250, building="Bâtiment central"),
        Room(code="A101", name="Salle A101", capacity=60, building="Bâtiment A"),
        Room(code="A102", name="Salle A102", capacity=60, building="Bâtiment A"),
        Room(code="B201", name="Salle B201", capacity=40, building="Bâtiment B"),
        Room(code="B202", name="Salle B202", capacity=40, building="Bâtiment B"),
        Room(code="LABO-1", name="Laboratoire 1", capacity=24, building="Bâtiment C"),
        Room(code="LABO-2", name="Laboratoire 2", capacity=24, building="Bâtiment C"),
        Room(code="LABO-3", name="Laboratoire 3", capacity=24, building="Bâtiment C"),
        Room(code="LABO-4", name="Laboratoire 4", capacity=24, building="Bâtiment C"),
    ]
    db.add_all(rooms)
    db.flush()

    # --- Timeslots ---------------------------------------------------------
    slots: dict[tuple[int, int], Timeslot] = {}
    windows = (("08:00", "09:30"), ("09:45", "11:15"), ("11:30", "13:00"))
    for day in range(5):
        for index, (start, end) in enumerate(windows):
            slot = Timeslot(day=day, start_time=start, end_time=end)
            slots[(day, index)] = slot
            db.add(slot)
    db.flush()

    # --- Modules -----------------------------------------------------------
    algo = Module(
        code="ALGO1", name="Algorithmique et structures de données",
        department_id=info.id, program_id=info_l1.id, group_name="G1",
        semester="S1", credits=6,
    )
    web = Module(
        code="WEB1", name="Développement Web",
        department_id=info.id, program_id=info_l1.id, group_name="G1",
        semester="S1", credits=4,
    )
    algo_g2 = Module(
        code="ALGO1-G2", name="Algorithmique et structures de données",
        department_id=info.id, program_id=info_l1.id, group_name="G2",
        semester="S1", credits=6,
    )
    analyse = Module(
        code="ANALYSE1", name="Analyse mathématique",
        department_id=maths.id, program_id=math_l1.id, group_name="G1",
        semester="S1", credits=6,
    )
    db.add_all([algo, web, algo_g2, analyse])
    db.flush()

    # --- Seances (no room/teacher/cohort overlap) --------------------------
    seances = [
        Seance(
            module_id=algo.id, room_id=rooms[0].id, teacher_id=teacher.id,
            timeslot_id=slots[(0, 0)].id, status="published", created_by=admin.id,
        ),
        Seance(
            module_id=web.id, room_id=rooms[6].id, teacher_id=teacher.id,
            timeslot_id=slots[(1, 1)].id, status="published", created_by=admin.id,
        ),
        Seance(
            module_id=algo_g2.id, room_id=rooms[1].id, teacher_id=teacher.id,
            timeslot_id=slots[(0, 1)].id, status="draft", created_by=admin.id,
        ),
        Seance(
            module_id=analyse.id, room_id=rooms[2].id, teacher_id=head.id,
            timeslot_id=slots[(1, 0)].id, status="published", created_by=admin.id,
        ),
    ]
    db.add_all(seances)
    db.flush()

    # --- Resources and versions -------------------------------------------
    resource = Resource(
        title="Cours 1 — Complexité algorithmique",
        description="Support de cours et exercices corrigés.",
        category="COURS",
        module_id=algo.id,
        uploaded_by=teacher.id,
    )
    web_resource = Resource(
        title="TD 1 — HTML et CSS",
        description="Feuille de travaux dirigés.",
        category="TD",
        module_id=web.id,
        uploaded_by=teacher.id,
    )
    db.add_all([resource, web_resource])
    db.flush()

    for number, note, body in (
        (1, "Version initiale", b"%PDF-1.4\n% ALGO1 cours v1\n"),
        (2, "Ajout des exercices", b"%PDF-1.4\n% ALGO1 cours v2\n"),
    ):
        stored, size = _store_file(f"algo1-v{number}.pdf", body)
        db.add(
            ResourceVersion(
                resource_id=resource.id,
                version_number=number,
                filename=f"algo1-v{number}.pdf",
                stored_name=stored,
                size=size,
                note=note,
                uploaded_by=teacher.id,
            )
        )
    stored, size = _store_file("web1-td1.pdf", b"%PDF-1.4\n% WEB1 TD1\n")
    db.add(
        ResourceVersion(
            resource_id=web_resource.id,
            version_number=1,
            filename="web1-td1.pdf",
            stored_name=stored,
            size=size,
            note="Version initiale",
            uploaded_by=teacher.id,
        )
    )

    # --- Attendance: 3 sessions, one student absent in all -----------------
    roster = (
        db.query(Student)
        .filter(Student.program_id == info_l1.id, Student.group_name == "G1")
        .order_by(Student.id)
        .all()
    )
    for offset in (2, 1, 0):
        session = AttendanceSession(
            seance_id=seances[0].id,
            date=date.today() - timedelta(days=offset),
            status="open" if offset == 0 else "closed",
            opened_by=teacher.id,
        )
        db.add(session)
        db.flush()
        for index, student in enumerate(roster):
            if index == 0:
                record_status = "absent"
            elif index == 1 and offset == 2:
                record_status = "late"
            else:
                record_status = "present"
            db.add(
                AttendanceRecord(
                    session_id=session.id,
                    student_id=student.id,
                    status=record_status,
                    method="manual",
                )
            )

    # --- Audit and notifications ------------------------------------------
    log(
        db,
        actor_id=admin.id,
        action="seed.dataset_created",
        target="ubma-pui-r2",
        details={
            "faculties": 1,
            "departments": 2,
            "groups": 3,
            "students": 90,
            "rooms": 10,
        },
    )
    notify(
        db,
        user_id=student_user.id,
        title="Emploi du temps publié",
        body="La séance ALGO1 du lundi 08:00 est disponible.",
    )

    db.commit()
    return {
        "seeded": True,
        "faculties": 1,
        "departments": 2,
        "programs": 2,
        "groups": 3,
        "students": 90,
        "rooms": 10,
        "users": 5,
        "resources": 2,
        "attendance_sessions": 3,
    }


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        summary = seed_data(db)
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
