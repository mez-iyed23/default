"""Configuration Django du projet R2 Pédagogie (socle partagé — P1).

Principes :

* aucune valeur secrète n'est écrite en dur : tout passe par l'environnement
  (voir ``.env.example`` à la racine du dépôt) ;
* PostgreSQL est la base de référence ; ``DB_ENGINE=sqlite`` n'existe que comme
  repli explicite lorsque aucune base PostgreSQL n'est joignable ;
* les réglages sont groupés par thème pour rester lisibles.
"""

from __future__ import annotations

from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .env import get, get_bool, get_choice, get_int, get_list, load_dotenv

# ---------------------------------------------------------------------------
# Chemins
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent  # -> backend/
REPO_DIR = BASE_DIR.parent  # -> racine du dépôt

# Le fichier .env de la racine est prioritaire, backend/.env sert de secours.
load_dotenv(REPO_DIR / ".env")
load_dotenv(BASE_DIR / ".env")

PROJECT_NAME = "R2 Pédagogie"
API_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Sécurité de base
# ---------------------------------------------------------------------------
DEBUG = get_bool("DJANGO_DEBUG", True)

SECRET_KEY = get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY est obligatoire lorsque DJANGO_DEBUG=False."
        )
    # Clé de développement uniquement : jamais utilisée hors DEBUG.
    SECRET_KEY = "django-insecure-dev-only-r2-pedagogie-ne-pas-utiliser-en-production"

# In dev mode allow LAN/mobile devices (Android emulator, real phone on Wi-Fi).
_default_hosts = ["127.0.0.1", "localhost", "10.0.2.2", ".localhost"]
# En DEBUG, toutes les adresses sont acceptées : un téléphone sur le réseau
# local (http://192.168.x.x:8000) et l'émulateur (http://10.0.2.2:8000) doivent
# joindre l'API, même si DJANGO_ALLOWED_HOSTS est défini dans .env.
if DEBUG:
    ALLOWED_HOSTS = ["*"]
else:
    ALLOWED_HOSTS = get_list("DJANGO_ALLOWED_HOSTS", _default_hosts)


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    # Django
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Tiers
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "drf_spectacular",
    # Socle partagé P1
    "core",
    "authentication",
    "authorization",
    "academic_structure",
    "audit",
    "notifications",
    "integrations",
    "workflows",
    # Modules metier partages
    "organization",  # M3 — taxonomie des ressources
    "access_control",  # M3 — groupes et inscriptions
    "uploads",  # M3 — ressources pedagogiques
    "versioning",  # M3 — versions et statistiques
    "forum",  # M3 — questions par module
    # M1 — emploi du temps (systeme unique : seances, salles, publication,
    # rattrapages ; l'ancien module ``timetable`` a ete retire, voir
    # ``manage.py import_legacy_timetable`` pour reprendre ses donnees).
    "schedule",
    "charges",  # M0 — fiches de voeux et affectation des charges (alimente M1)
    "attendance",  # M2 — presences
    "mobile_api",  # API dédiée à l'application mobile Flutter
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Sert les fichiers statiques directement depuis gunicorn (pas de serveur
    # web séparé en déploiement PaaS type Render).
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Traçabilité : identifiant de requête réutilisé par l'audit et les logs.
    "core.middleware.RequestIDMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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


# ---------------------------------------------------------------------------
# Base de données
# ---------------------------------------------------------------------------
DB_ENGINE = get_choice("DB_ENGINE", ["postgresql", "sqlite"], "postgresql")

if DB_ENGINE == "sqlite":
    # Repli de développement / tests hors PostgreSQL. Ne pas utiliser en prod.
    # ``DB_NAME`` désigne la base PostgreSQL : pour SQLite on utilise le fichier
    # du dépôt (``backend/db.sqlite3``), surchargeable par ``DB_SQLITE_PATH``.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": get("DB_SQLITE_PATH", "") or str(BASE_DIR / "db.sqlite3"),
            "ATOMIC_REQUESTS": True,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": get("DB_NAME", "r2_pedagogie"),
            "USER": get("DB_USER", "r2_pedagogie"),
            "PASSWORD": get("DB_PASSWORD", ""),
            "HOST": get("DB_HOST", "127.0.0.1"),
            "PORT": get("DB_PORT", "5432"),
            "CONN_MAX_AGE": get_int("DB_CONN_MAX_AGE", 60),
            "OPTIONS": {
                # Échoue vite si le serveur PostgreSQL n'est pas démarré.
                "connect_timeout": get_int("DB_CONNECT_TIMEOUT", 5),
            },
            "ATOMIC_REQUESTS": True,
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Un seul cache local suffit au prototype (throttling inclus).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "r2-pedagogie",
    }
}


# ---------------------------------------------------------------------------
# Authentification
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "authentication.User"

AUTHENTICATION_BACKENDS = [
    # Authentification dédiée : matricule normalisé, comptes inactifs refusés.
    "authentication.backends.MatriculeBackend",
    "django.contrib.auth.backends.ModelBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Durée de vie des sessions (secondes) : 12 h.
SESSION_COOKIE_AGE = get_int("SESSION_COOKIE_AGE", 12 * 60 * 60)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"


# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "fr-fr"
# Horaires de seances saisis et affiches en heure locale (Universite Badji
# Mokhtar, Annaba) : "UTC" ici decalait silencieusement toute heure saisie
# d'une heure, ce qui faisait croire au serveur qu'une seance en cours
# n'avait "pas encore commence" (RG-09) et rejetait les pointages QR valides.
TIME_ZONE = "Africa/Algiers"
USE_I18N = True
USE_TZ = True


# ---------------------------------------------------------------------------
# Fichiers statiques et médias
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            # Hors DEBUG : fichiers compressés + hachés, servis par WhiteNoise.
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}


# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    # L'ordre compte : DRF renvoie 401 (et non 403) uniquement si le *premier*
    # authentificateur sait produire un en-tête WWW-Authenticate. Le jeton
    # doit donc passer avant la session.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # Jeton : appels API scriptés, clients front et tests.
        "rest_framework.authentication.TokenAuthentication",
        # Session : admin Django et API navigable (CSRF appliqué).
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.drf_exception_handler",
    "DEFAULT_FILTER_BACKENDS": [
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "login": get("LOGIN_THROTTLE_RATE", "60/min"),
        "password_change": get("PASSWORD_CHANGE_THROTTLE_RATE", "10/min"),
    },
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

if DEBUG:
    # L'API navigable n'est exposée qu'en développement.
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ]
else:
    REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [
        "rest_framework.renderers.JSONRenderer",
    ]

SPECTACULAR_SETTINGS = {
    "TITLE": f"{PROJECT_NAME} — API",
    "DESCRIPTION": (
        "API du socle backend partagé (authentification, autorisation, "
        "structure académique, audit, notifications, intégrations, workflows)."
    ),
    "VERSION": API_VERSION,
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SORT_OPERATIONS": False,
    "SECURITY": [{"tokenAuth": []}],
}


# ---------------------------------------------------------------------------
# CORS / CSRF (le front est un projet séparé)
# ---------------------------------------------------------------------------
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = get_list(
    "CORS_ALLOWED_ORIGINS",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "capacitor://localhost",
        "http://localhost",
        "https://localhost",
    ],
)
# Dev/mobile: allow all origins by default when DEBUG so the Capacitor Android app
# (capacitor://localhost) and LAN phones (http://192.168.x.x) can call the API.
# DRF Token auth is used (Authorization header), so CORS-all is safe in dev.
CORS_ALLOW_ALL_ORIGINS = True if DEBUG else get_bool("CORS_ALLOW_ALL_ORIGINS", False)
CSRF_TRUSTED_ORIGINS = get_list(
    "CSRF_TRUSTED_ORIGINS",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost",
        "https://localhost",
        "capacitor://localhost",
    ],
)


# ---------------------------------------------------------------------------
# Dépôt de ressources (M3) : formats et taille maximale (R-01)
# ---------------------------------------------------------------------------
RESOURCE_ALLOWED_EXTENSIONS = ("pdf", "ppt", "pptx", "mp4")
RESOURCE_MAX_UPLOAD_BYTES = get_int("RESOURCE_MAX_UPLOAD_BYTES", 100 * 1024 * 1024)


# ---------------------------------------------------------------------------
# Intégrations externes simulées (PROGRES / R13)
# ---------------------------------------------------------------------------
INTEGRATIONS_MODE = get_choice("INTEGRATIONS_MODE", ["mock", "http"], "mock")
INTEGRATIONS_TIMEOUT = get_int("INTEGRATIONS_TIMEOUT", 10)
INTEGRATIONS_MAX_ATTEMPTS = get_int("INTEGRATIONS_MAX_ATTEMPTS", 2)

PROGRES = {
    "BASE_URL": get("PROGRES_BASE_URL", ""),
    "API_KEY": get("PROGRES_API_KEY", ""),
    "PAGE_SIZE": get_int("PROGRES_PAGE_SIZE", 50),
}

R13 = {
    "BASE_URL": get("R13_BASE_URL", ""),
    "API_KEY": get("R13_API_KEY", ""),
}


# ---------------------------------------------------------------------------
# Email (notifications par courriel, en plus de la notification en app)
# ---------------------------------------------------------------------------
EMAIL_HOST = get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = get_int("EMAIL_PORT", 587)
EMAIL_USE_TLS = get_bool("EMAIL_USE_TLS", True)
EMAIL_HOST_USER = get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = get("DEFAULT_FROM_EMAIL", "") or EMAIL_HOST_USER or "no-reply@r2-pedagogie.local"

# SMTP seulement si des identifiants sont fournis ; sinon repli console (dev),
# jamais d'echec silencieux ni de tentative reseau sans compte configure.
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD
    else "django.core.mail.backends.console.EmailBackend"
)

# Active l'envoi d'un email a chaque notification en app (voir
# notifications.services.notify). Desactivable sans toucher au code.
NOTIFY_BY_EMAIL = get_bool("NOTIFY_BY_EMAIL", bool(EMAIL_HOST_USER and EMAIL_HOST_PASSWORD))


# ---------------------------------------------------------------------------
# Journalisation
# ---------------------------------------------------------------------------
LOG_LEVEL = get("DJANGO_LOG_LEVEL", "INFO")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "{levelname} {asctime} {name} [{request_id}] {message}",
            "style": "{",
        },
        "simple": {"format": "{levelname} {message}", "style": "{"},
    },
    "filters": {
        "request_id": {"()": "core.logutils.RequestIDFilter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
            "filters": ["request_id"],
        },
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "r2": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
        "r2.integrations": {
            "handlers": ["console"],
            "level": get("INTEGRATIONS_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
    },
}
