"""Pydantic request/response contracts for the FastAPI service."""

from __future__ import annotations

from datetime import date as date_type
from typing import Literal

from pydantic import BaseModel, Field


Role = Literal["A1", "A2", "A3", "N1", "N2", "N3"]


class LoginRequest(BaseModel):
    email: str | None = None
    matricule: str | None = None
    password: str = Field(min_length=1)


class UserOut(BaseModel):
    id: int
    email: str
    matricule: str
    full_name: str
    role: Role
    department_id: int | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class DemoProfile(BaseModel):
    role: Role
    matricule: str
    full_name: str
    email: str


class SeanceCreate(BaseModel):
    module_id: int
    room_id: int
    timeslot_id: int
    teacher_id: int | None = None


class SeanceStatusUpdate(BaseModel):
    status: Literal["locked", "published"]


class AttendanceSessionCreate(BaseModel):
    seance_id: int
    date: date_type | None = None


class AttendanceMark(BaseModel):
    student_id: int
    status: Literal["present", "absent", "late", "justified"]


class AttendanceBulkMark(BaseModel):
    records: list[AttendanceMark]


class JustificationCreate(BaseModel):
    text: str = Field(min_length=3, max_length=2000)


class JustificationDecision(BaseModel):
    approved: bool


class QRScanRequest(BaseModel):
    token: str


class ResourceCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = ""
    category: Literal["COURS", "TD", "TP", "ANNALES", "BIBLIOGRAPHIES"] = "COURS"
    module_id: int
