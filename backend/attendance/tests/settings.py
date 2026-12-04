"""Reglages de test P3 derives du vrai projet partage (P1).

Aucun reglage partage n'est duplique : tout vient de ``config.settings``, et
seules les valeurs necessaires aux tests sont surchargees (base SQLite en
memoire, medias temporaires, ajout de l'application ``attendance`` qui n'est
pas encore declaree dans ``INSTALLED_APPS`` du socle).

    cd backend
    python -m django test attendance --settings=attendance.tests.settings
"""
from __future__ import annotations

import os
import tempfile

from config.settings import *  # noqa: F401,F403

_TEST_MEDIA = os.path.join(tempfile.gettempdir(), "attendance-test-media")
os.makedirs(_TEST_MEDIA, exist_ok=True)
os.makedirs(os.path.join(_TEST_MEDIA, "private"), exist_ok=True)

# L'application P3 doit etre chargee meme si le socle ne la declare pas.
if "attendance" not in INSTALLED_APPS:  # noqa: F405
    INSTALLED_APPS = [*INSTALLED_APPS, "attendance"]  # noqa: F405

ROOT_URLCONF = "attendance.tests.urls"

# Base isolee : PostgreSQL n'est pas requis pour la suite de tests.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

MEDIA_ROOT = _TEST_MEDIA
ATTENDANCE_PRIVATE_MEDIA_ROOT = os.path.join(_TEST_MEDIA, "private")

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Les seuils restent ceux du module ; ils sont surcharges dans certains tests.
ATTENDANCE_JUSTIFICATION_DEADLINE_DAYS = 3
