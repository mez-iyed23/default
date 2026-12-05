"""QR code dynamique : jeton HMAC tournant toutes les 20 secondes (RG-10)."""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import io
import secrets

from django.conf import settings
from django.utils import timezone

from .constants import QR_ROTATION_SECONDS

DEFAULT_GRACE_WINDOWS = 1


def rotation_seconds() -> int:
    value = getattr(settings, "ATTENDANCE_QR_ROTATION_SECONDS", QR_ROTATION_SECONDS)
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return QR_ROTATION_SECONDS


def grace_windows() -> int:
    value = getattr(settings, "ATTENDANCE_QR_GRACE_WINDOWS", DEFAULT_GRACE_WINDOWS)
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return DEFAULT_GRACE_WINDOWS


def new_secret() -> str:
    return secrets.token_hex(20)


def current_slot(now=None) -> int:
    moment = now or timezone.now()
    return int(moment.timestamp()) // rotation_seconds()


def _signature(secret: str, session_id: int, slot: int) -> str:
    digest = hmac.new(
        secret.encode("utf-8"), f"{session_id}:{slot}".encode("utf-8"), hashlib.sha256
    ).digest()[:10]
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def make_token(session, now=None) -> str:
    """Jeton lisible par le client : `<session>.<slot>.<signature>`.

    Le creneau est calcule une seule fois : deux appels a ``current_slot`` a
    cheval sur une rotation produiraient un jeton dont l'etiquette et la
    signature ne correspondent pas.
    """
    slot = current_slot(now)
    return f"{session.pk}.{slot}.{_signature(session.qr_secret, session.pk, slot)}"


def token_state(session, now=None) -> dict:
    moment = now or timezone.now()
    seconds = rotation_seconds()
    slot = current_slot(moment)
    signature = _signature(session.qr_secret, session.pk, slot)
    remaining = seconds - (int(moment.timestamp()) % seconds)
    return {
        "token": f"{session.pk}.{slot}.{signature}",
        "slot": slot,
        "expires_in": remaining,
        "rotation_seconds": seconds,
        "expires_at": moment.timestamp() + remaining,
    }


def verify_token(session, token: str, now=None) -> tuple[bool, str]:
    """Valide le jeton : format, seance, fenetre temporelle et signature HMAC."""
    if not token or not isinstance(token, str):
        return False, "MALFORMED"
    if not session.qr_secret:
        return False, "NOT_STARTED"
    parts = token.strip().split(".")
    if len(parts) != 3:
        return False, "MALFORMED"
    raw_session, raw_slot, signature = parts
    try:
        token_session = int(raw_session)
        token_slot = int(raw_slot)
    except (TypeError, ValueError):
        return False, "MALFORMED"
    if token_session != int(session.pk):
        return False, "WRONG_SESSION"

    moment = now or timezone.now()
    current = current_slot(moment)
    oldest = current - grace_windows()
    if token_slot > current:
        return False, "FUTURE_TOKEN"
    if token_slot < oldest:
        return False, "EXPIRED"

    expected = _signature(session.qr_secret, session.pk, token_slot)
    try:
        valid = hmac.compare_digest(expected, signature)
    except (TypeError, binascii.Error):
        return False, "MALFORMED"
    if not valid:
        return False, "INVALID_SIGNATURE"
    return True, "OK"


def qr_svg(data: str) -> str | None:
    """SVG du QR code ; None si la dependance `qrcode` est absente."""
    try:
        import qrcode
        import qrcode.image.svg
    except Exception:  # pragma: no cover - dependance optionnelle
        return None
    image = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    buffer = io.BytesIO()
    image.save(buffer)
    return buffer.getvalue().decode("utf-8")


def qr_matrix(data: str) -> list[list[bool]] | None:
    """Matrice binaire du QR code (pour le dessin dans un PDF)."""
    try:
        import qrcode
    except Exception:  # pragma: no cover - dependance optionnelle
        return None
    code = qrcode.QRCode(border=1)
    code.add_data(data)
    code.make(fit=True)
    return code.get_matrix()
