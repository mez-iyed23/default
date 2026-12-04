"""JWT authentication, server-side RBAC and signed rotating QR tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User

JWT_SECRET = os.getenv("FASTAPI_JWT_SECRET", "fastapi-dev-secret-change-me")
JWT_ALGORITHM = "HS256"
TOKEN_TTL_HOURS = 12

QR_ROTATION_SECONDS = 10
QR_GRACE_WINDOWS = 1

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split("$", 1)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000
    ).hex()
    return hmac.compare_digest(expected, digest)


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "matricule": user.matricule,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=TOKEN_TTL_HOURS)).timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton expiré.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton invalide.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Jeton invalide.") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Compte introuvable ou inactif.")
    return user


def require_roles(*roles: str):
    """Dependency factory enforcing a server-side role allow-list."""

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Rôle insuffisant pour cette action.",
            )
        return user

    return dependency


# ---------------------------------------------------------------------------
# QR tokens: <session>.<slot>.<HMAC>, rotated every 10 seconds
# ---------------------------------------------------------------------------


def qr_slot(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // QR_ROTATION_SECONDS)


def _qr_signature(secret: str, session_id: int, slot: int) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        f"{session_id}:{slot}".encode("utf-8"),
        hashlib.sha256,
    ).digest()[:10]
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def qr_state(session) -> dict:
    now = time.time()
    slot = qr_slot(now)
    remaining = QR_ROTATION_SECONDS - (now % QR_ROTATION_SECONDS)
    return {
        "session_id": session.id,
        "token": f"{session.id}.{slot}.{_qr_signature(session.qr_secret, session.id, slot)}",
        "slot": slot,
        "expires_in": round(remaining, 1),
        "rotation_seconds": QR_ROTATION_SECONDS,
    }


def verify_qr(session, token: str) -> tuple[bool, str]:
    if not session.qr_secret:
        return False, "NOT_STARTED"
    try:
        raw_session, raw_slot, signature = token.strip().split(".")
        token_session = int(raw_session)
        token_slot = int(raw_slot)
    except (AttributeError, TypeError, ValueError):
        return False, "MALFORMED"
    if token_session != int(session.id):
        return False, "WRONG_SESSION"
    current = qr_slot()
    if token_slot > current:
        return False, "FUTURE_TOKEN"
    if token_slot < current - QR_GRACE_WINDOWS:
        return False, "EXPIRED"
    expected = _qr_signature(session.qr_secret, session.id, token_slot)
    return hmac.compare_digest(expected, signature), "OK"
