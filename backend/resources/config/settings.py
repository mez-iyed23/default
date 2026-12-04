"""Réglages Django du backend P4 — M3.

Le projet est volontairement autonome dans ``backend/resources`` afin de ne pas
interférer avec les périmètres P1, P2 et P3.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-p4-m3-dev-only-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    # Applications du périmètre P4 — M3.
    "organization",
    "access_control",
    "uploads",
    "versioning",
    "forum",
    "rest_framework.authtoken",
    # Module M1 — emploi du temps (schedule).
    "timetable",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # CORS en premier : les pré-vols OPTIONS sont répondus avant le CSRF.
    "config.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# R-01 : formats et taille maximale acceptés pour un dépôt de ressource.
RESOURCE_ALLOWED_EXTENSIONS = ("pdf", "ppt", "pptx", "mp4")
RESOURCE_MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 Mo

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

# Service externe R13 (disponibilité des salles) simulé.
# Vide → mock embarqué (timetable.views.R13MockDisponibiliteView).
# Renseigné → appel HTTP ; en cas d'échec, mode dégradé explicite.
R13_BASE_URL = os.environ.get("R13_BASE_URL", "").strip()

# Origines autorisées à appeler l'API depuis un navigateur (frontend Vite).
CORS_ALLOWED_ORIGINS = [
    origine.strip()
    for origine in os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://127.0.0.1:5173,http://localhost:5173,"
        "http://127.0.0.1:4173,http://localhost:4173",
    ).split(",")
    if origine.strip()
]
# Utile derrière un proxy HTTPS : mêmes origines de confiance pour le CSRF.
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS
