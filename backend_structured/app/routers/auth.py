"""Login, current profile and demo profile switcher."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..audit import log
from ..database import get_db
from ..models import User
from ..schemas import DemoProfile, LoginRequest, TokenOut, UserOut
from ..security import (
    create_access_token,
    get_current_user,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Authentification"])

DEMO_MATRICULES = ("N3-RECTORAT", "N1-INFO", "ENS-0042", "20250001", "A3-LOG")


def user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "matricule": user.matricule,
        "full_name": user.full_name,
        "role": user.role,
        "department_id": user.department_id,
    }


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = (payload.email or payload.matricule or "").strip()
    if not identifier:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fournir un email ou un matricule.",
        )

    user = (
        db.query(User)
        .filter(or_(User.email == identifier, User.matricule == identifier))
        .first()
    )
    if user is None or not user.is_active or not verify_password(
        payload.password, user.password_hash
    ):
        log(
            db,
            actor_id=None,
            action="auth.login_failed",
            target=identifier,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides.",
        )

    log(db, actor_id=user.id, action="auth.login", target=user.matricule)
    db.commit()
    return {
        "access_token": create_access_token(user),
        "token_type": "bearer",
        "user": user_payload(user),
    }


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user_payload(user)


@router.get("/demo-profiles", response_model=list[DemoProfile])
def demo_profiles(db: Session = Depends(get_db)):
    users = (
        db.query(User)
        .filter(User.matricule.in_(DEMO_MATRICULES))
        .order_by(User.role.desc())
        .all()
    )
    return [
        {
            "role": u.role,
            "matricule": u.matricule,
            "full_name": u.full_name,
            "email": u.email,
        }
        for u in users
    ]
