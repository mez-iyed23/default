"""SQLAlchemy engine and session management for the FastAPI service.

The Django service keeps its own settings and database. This app is the
FastAPI-shaped layer described by the ubma-pui-r2 tree and stores its demo
data in ``backend/fastapi.db`` unless ``FASTAPI_DATABASE_URL`` is set.
"""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_URL = f"sqlite:///{BASE_DIR / 'fastapi.db'}"
DATABASE_URL = os.getenv("FASTAPI_DATABASE_URL", DEFAULT_DATABASE_URL)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(
    bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
)


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model."""


def get_db():
    """Yield one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
