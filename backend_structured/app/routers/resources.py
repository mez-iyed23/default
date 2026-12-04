"""M3 — resource vault: tree navigation, versions and direct-link guard."""

from __future__ import annotations

import os
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..audit import log
from ..database import get_db
from ..models import (
    Department,
    Faculty,
    Module,
    Program,
    Resource,
    ResourceVersion,
    Student,
    User,
)
from ..security import get_current_user, require_roles

router = APIRouter(prefix="/resources", tags=["M3 — Ressources"])

STAFF_ROLES = ("A2", "N1", "N3")
CATEGORIES = {"COURS", "TD", "TP", "ANNALES", "BIBLIOGRAPHIES"}

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MEDIA_ROOT = Path(os.getenv("FASTAPI_MEDIA_ROOT", BASE_DIR / "media" / "fastapi"))


def _student_for_user(db: Session, user: User) -> Student | None:
    return (
        db.query(Student)
        .filter(
            (Student.user_id == user.id) | (Student.matricule == user.matricule)
        )
        .first()
    )


def _ensure_access(db: Session, user: User, module: Module) -> None:
    """Students only reach modules of their own program and group."""
    if user.role != "A1":
        return
    student = _student_for_user(db, user)
    if (
        student is None
        or student.program_id != module.program_id
        or student.group_name != module.group_name
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "forbidden",
                "message": "Accès direct refusé : ressource hors de votre groupe.",
            },
        )


def _latest_version(db: Session, resource_id: int) -> ResourceVersion | None:
    return (
        db.query(ResourceVersion)
        .filter(ResourceVersion.resource_id == resource_id)
        .order_by(ResourceVersion.version_number.desc())
        .first()
    )


def _payload(resource: Resource, module: Module, latest: ResourceVersion | None) -> dict:
    return {
        "id": resource.id,
        "title": resource.title,
        "description": resource.description,
        "category": resource.category,
        "module": {"id": module.id, "code": module.code, "name": module.name},
        "latest_version": latest.version_number if latest else None,
        "filename": latest.filename if latest else None,
        "size": latest.size if latest else None,
        "created_at": resource.created_at,
    }


def _get_resource(db: Session, resource_id: int) -> tuple[Resource, Module]:
    resource = db.get(Resource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Ressource introuvable.")
    module = db.get(Module, resource.module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Module introuvable.")
    return resource, module


def _save_upload(data: bytes, filename: str) -> tuple[str, int]:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename or "fichier").name or "fichier"
    stored_name = f"{uuid4().hex}_{safe_name}"
    destination = MEDIA_ROOT / stored_name
    destination.write_bytes(data)
    return stored_name, len(data)


@router.get("/tree")
def tree(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    student = _student_for_user(db, user) if user.role == "A1" else None

    faculties = []
    for faculty in db.query(Faculty).order_by(Faculty.name):
        departments = []
        for department in (
            db.query(Department)
            .filter(Department.faculty_id == faculty.id)
            .order_by(Department.name)
        ):
            programs = []
            for program in (
                db.query(Program)
                .filter(Program.department_id == department.id)
                .order_by(Program.code)
            ):
                modules = []
                for module in (
                    db.query(Module)
                    .filter(Module.program_id == program.id)
                    .order_by(Module.code)
                ):
                    if student and (
                        student.program_id != module.program_id
                        or student.group_name != module.group_name
                    ):
                        continue
                    count = (
                        db.query(func.count(Resource.id))
                        .filter(Resource.module_id == module.id)
                        .scalar()
                        or 0
                    )
                    modules.append(
                        {
                            "id": module.id,
                            "code": module.code,
                            "name": module.name,
                            "group": module.group_name,
                            "resources": count,
                        }
                    )
                programs.append(
                    {
                        "id": program.id,
                        "code": program.code,
                        "name": program.name,
                        "level": program.level,
                        "modules": modules,
                    }
                )
            departments.append(
                {
                    "id": department.id,
                    "code": department.code,
                    "name": department.name,
                    "programs": programs,
                }
            )
        faculties.append(
            {
                "id": faculty.id,
                "code": faculty.code,
                "name": faculty.name,
                "departments": departments,
            }
        )
    return faculties


@router.get("")
def list_resources(
    module_id: int | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Resource, Module).join(Module, Resource.module_id == Module.id)
    if module_id is not None:
        query = query.filter(Resource.module_id == module_id)
    if category:
        query = query.filter(Resource.category == category.upper())
    if user.role == "A1":
        student = _student_for_user(db, user)
        if student is None:
            return []
        query = query.filter(
            Module.program_id == student.program_id,
            Module.group_name == student.group_name,
        )
    rows = query.order_by(Resource.created_at.desc()).all()
    return [
        _payload(resource, module, _latest_version(db, resource.id))
        for resource, module in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_resource(
    title: str = Form(...),
    description: str = Form(""),
    category: str = Form("COURS"),
    module_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    if category.upper() not in CATEGORIES:
        raise HTTPException(status_code=400, detail="Catégorie inconnue.")
    module = db.get(Module, module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Module introuvable.")

    content = await file.read()
    stored_name, size = _save_upload(content, file.filename or "fichier")
    resource = Resource(
        title=title,
        description=description,
        category=category.upper(),
        module_id=module.id,
        uploaded_by=user.id,
    )
    db.add(resource)
    db.flush()
    version = ResourceVersion(
        resource_id=resource.id,
        version_number=1,
        filename=Path(file.filename or "fichier").name,
        stored_name=stored_name,
        size=size,
        note="Version initiale",
        uploaded_by=user.id,
    )
    db.add(version)
    log(
        db,
        actor_id=user.id,
        action="resources.created",
        target=f"resource:{resource.id}",
        details={"module": module.code, "version": 1},
    )
    db.commit()
    db.refresh(resource)
    return _payload(resource, module, version)


@router.get("/{resource_id}")
def get_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resource, module = _get_resource(db, resource_id)
    _ensure_access(db, user, module)
    versions = (
        db.query(ResourceVersion)
        .filter(ResourceVersion.resource_id == resource.id)
        .order_by(ResourceVersion.version_number.desc())
        .all()
    )
    return {
        **_payload(resource, module, versions[0] if versions else None),
        "versions": [
            {
                "version": version.version_number,
                "filename": version.filename,
                "size": version.size,
                "note": version.note,
                "created_at": version.created_at,
            }
            for version in versions
        ],
    }


@router.post("/{resource_id}/versions", status_code=status.HTTP_201_CREATED)
async def add_version(
    resource_id: int,
    file: UploadFile = File(...),
    note: str = Form(""),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*STAFF_ROLES)),
):
    resource, module = _get_resource(db, resource_id)
    last = _latest_version(db, resource.id)
    next_number = (last.version_number + 1) if last else 1

    content = await file.read()
    stored_name, size = _save_upload(content, file.filename or "fichier")
    version = ResourceVersion(
        resource_id=resource.id,
        version_number=next_number,
        filename=Path(file.filename or "fichier").name,
        stored_name=stored_name,
        size=size,
        note=note,
        uploaded_by=user.id,
    )
    db.add(version)
    log(
        db,
        actor_id=user.id,
        action="resources.version_added",
        target=f"resource:{resource.id}",
        details={"version": next_number, "module": module.code},
    )
    db.commit()
    return {
        "resource_id": resource.id,
        "version": version.version_number,
        "filename": version.filename,
        "size": version.size,
        "note": version.note,
    }


@router.get("/{resource_id}/versions")
def list_versions(
    resource_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resource, module = _get_resource(db, resource_id)
    _ensure_access(db, user, module)
    versions = (
        db.query(ResourceVersion)
        .filter(ResourceVersion.resource_id == resource.id)
        .order_by(ResourceVersion.version_number.desc())
        .all()
    )
    return [
        {
            "version": version.version_number,
            "filename": version.filename,
            "size": version.size,
            "note": version.note,
            "created_at": version.created_at,
        }
        for version in versions
    ]


@router.get("/{resource_id}/download")
def download(
    resource_id: int,
    version: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    resource, module = _get_resource(db, resource_id)
    _ensure_access(db, user, module)

    if version is None:
        target = _latest_version(db, resource.id)
    else:
        target = (
            db.query(ResourceVersion)
            .filter(
                ResourceVersion.resource_id == resource.id,
                ResourceVersion.version_number == version,
            )
            .first()
        )
    if target is None:
        raise HTTPException(status_code=404, detail="Version introuvable.")

    path = MEDIA_ROOT / target.stored_name
    if not path.is_file():
        raise HTTPException(status_code=410, detail="Fichier absent du stockage.")
    return FileResponse(path, filename=target.filename)
