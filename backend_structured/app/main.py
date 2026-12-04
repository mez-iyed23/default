"""FastAPI entrypoint: OpenAPI, CORS, health and router registration."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from .database import Base, SessionLocal, engine
from .routers import attendance, auth, resources, timetable
from .seed import seed_data

PROJECT_NAME = "UBMA PUI R2 — API"
API_VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_data(db)
    yield


app = FastAPI(
    title=PROJECT_NAME,
    version=API_VERSION,
    description=(
        "M1 emploi du temps, M2 présences (QR), M3 ressources, "
        "authentification JWT et RBAC serveur."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (auth, timetable, attendance, resources):
    app.include_router(module.router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["Santé"])
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "project": PROJECT_NAME,
        "version": API_VERSION,
        "database": engine.url.get_backend_name(),
    }


@app.get("/", include_in_schema=False)
def root():
    return {
        "service": PROJECT_NAME,
        "docs": "/docs",
        "openapi": "/openapi.json",
        "health": "/api/v1/health",
    }
