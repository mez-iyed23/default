"""SQLAlchemy ORM for the FastAPI layer (M1, M2, M3, audit, notifications)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    matricule = Column(String(32), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(8), nullable=False, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)


class Faculty(Base):
    __tablename__ = "faculties"

    id = Column(Integer, primary_key=True)
    code = Column(String(16), unique=True, nullable=False)
    name = Column(String(255), nullable=False)


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True)
    code = Column(String(16), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    faculty_id = Column(Integer, ForeignKey("faculties.id"), nullable=False)


class Program(Base):
    __tablename__ = "programs"

    id = Column(Integer, primary_key=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    level = Column(Integer, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True)
    matricule = Column(String(32), unique=True, nullable=False, index=True)
    first_name = Column(String(120), nullable=False)
    last_name = Column(String(120), nullable=False)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    group_name = Column(String(16), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)


class Module(Base):
    __tablename__ = "modules"

    id = Column(Integer, primary_key=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("programs.id"), nullable=False)
    group_name = Column(String(16), nullable=False)
    semester = Column(String(8), nullable=False)
    credits = Column(Integer, nullable=False, default=3)


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    capacity = Column(Integer, nullable=False)
    building = Column(String(120), nullable=False)


class Timeslot(Base):
    __tablename__ = "timeslots"

    id = Column(Integer, primary_key=True)
    day = Column(Integer, nullable=False)  # 0 = Monday
    start_time = Column(String(5), nullable=False)
    end_time = Column(String(5), nullable=False)


class Seance(Base):
    __tablename__ = "seances"

    id = Column(Integer, primary_key=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    timeslot_id = Column(Integer, ForeignKey("timeslots.id"), nullable=False)
    status = Column(String(16), nullable=False, default="draft")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("module_id", "timeslot_id", name="uq_seance_module_slot"),
    )


class AttendanceSession(Base):
    __tablename__ = "attendance_sessions"

    id = Column(Integer, primary_key=True)
    seance_id = Column(Integer, ForeignKey("seances.id"), nullable=False)
    date = Column(Date, nullable=False)
    status = Column(String(16), nullable=False, default="open")
    qr_secret = Column(String(64), nullable=True)
    opened_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id = Column(Integer, primary_key=True)
    session_id = Column(
        Integer, ForeignKey("attendance_sessions.id"), nullable=False, index=True
    )
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    status = Column(String(16), nullable=False, default="absent")
    method = Column(String(16), nullable=False, default="manual")
    marked_at = Column(DateTime(timezone=True), nullable=True)
    justification = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_record_session_student"),
    )


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False, default="")
    category = Column(String(32), nullable=False, default="COURS")
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ResourceVersion(Base):
    __tablename__ = "resource_versions"

    id = Column(Integer, primary_key=True)
    resource_id = Column(
        Integer, ForeignKey("resources.id"), nullable=False, index=True
    )
    version_number = Column(Integer, nullable=False)
    filename = Column(String(255), nullable=False)
    stored_name = Column(String(255), nullable=False)
    size = Column(Integer, nullable=False)
    note = Column(String(255), nullable=False, default="")
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("resource_id", "version_number", name="uq_resource_version"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(64), nullable=False, index=True)
    target = Column(String(255), nullable=False, default="")
    details = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=False, default="")
    read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
