"""Validation stricte des fichiers déposés (R-01)."""

import os

from django.conf import settings
from django.core.exceptions import ValidationError

DEFAULT_ALLOWED_EXTENSIONS = ("pdf", "ppt", "pptx", "mp4")
DEFAULT_MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 Mo


def get_extension(filename: str) -> str:
    return os.path.splitext(filename or "")[1].lower().lstrip(".")


def get_allowed_extensions() -> tuple[str, ...]:
    extensions = getattr(
        settings, "RESOURCE_ALLOWED_EXTENSIONS", DEFAULT_ALLOWED_EXTENSIONS
    )
    return tuple(extension.lower().lstrip(".") for extension in extensions)


def get_max_upload_bytes() -> int:
    return int(getattr(settings, "RESOURCE_MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES))


def format_max_size(max_bytes: int) -> str:
    return f"{max_bytes / (1024 * 1024):.0f} Mo"


def validate_resource_file(fichier) -> None:
    """N'accepte que PDF, PPT, PPTX et MP4 sous la taille maximale configurée."""
    if fichier is None:
        raise ValidationError("Aucun fichier fourni.")

    extension = get_extension(getattr(fichier, "name", ""))
    allowed = get_allowed_extensions()
    if extension not in allowed:
        formats = ", ".join(f".{item}" for item in allowed)
        raise ValidationError(
            f"Format non autorisé « .{extension or '?'} ». Formats acceptés : {formats}."
        )

    taille = int(getattr(fichier, "size", 0) or 0)
    if taille <= 0:
        raise ValidationError("Le fichier est vide.")

    max_bytes = get_max_upload_bytes()
    if taille > max_bytes:
        raise ValidationError(
            f"Fichier trop volumineux ({taille} octets). "
            f"Taille maximale autorisée : {format_max_size(max_bytes)}."
        )
