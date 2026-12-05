"""Connexion du portail mobile : double rôle étudiant (A1) / professeur (A2)."""

from __future__ import annotations

from django.contrib.auth import authenticate, login as django_login
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.constants import AuditAction
from audit.services import log_event
from authorization.services import role_codes_for
from core.exceptions import build_error_payload

from .serializers import MobileLoginSerializer
from .services import professor_profile, student_profile

PORTAL_ROLES = {"student": "A1", "professor": "A2"}
PORTAL_LABELS = {"student": "فضاء الطالب", "professor": "فضاء الأستاذ"}
ROLE_PORTALS = {"A1": "student", "A2": "professor"}
ROLE_LABELS = {"A1": "فضاء الطالب", "A2": "فضاء الأستاذ"}


def _error(request, code: str, message: str) -> dict:
    return build_error_payload(
        code, message, request_id=getattr(request, "request_id", "")
    )


class MobileLoginView(APIView):
    """Authentifie un utilisateur et renvoie le jeton, le rôle et le profil.

    Le portail choisi dans l'application est vérifié strictement : un compte
    A1 ne peut pas se connecter à l'espace professeur (et inversement).
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_scope = "login"

    def post(self, request):
        serializer = MobileLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = authenticate(
            request,
            username=data["matricule"],
            password=data["password"],
        )
        if user is None:
            log_event(
                action=AuditAction.AUTH_LOGIN_FAILED,
                metadata={
                    "matricule": str(data["matricule"]).strip().upper()
                },
                request=request,
            )
            return Response(
                _error(
                    request,
                    "not_authenticated",
                    "رقم التسجيل أو كلمة المرور غير صحيحة.",
                ),
                status=status.HTTP_401_UNAUTHORIZED,
            )

        codes = role_codes_for(user)
        portal = str(data.get("portal") or "").strip()
        if portal:
            required = PORTAL_ROLES[portal]
            if required not in codes:
                return Response(
                    _error(
                        request,
                        "wrong_portal",
                        f"هذا الحساب لا ينتمي إلى {PORTAL_LABELS[portal]} ({required}).",
                    ),
                    status=status.HTTP_403_FORBIDDEN,
                )
            role = required
        elif "A1" in codes:
            role = "A1"
        elif "A2" in codes:
            role = "A2"
        else:
            return Response(
                _error(
                    request,
                    "permission_denied",
                    "هذا الحساب غير مصرح له باستخدام تطبيق الهاتف.",
                ),
                status=status.HTTP_403_FORBIDDEN,
            )

        django_login(request, user)
        token, _created = Token.objects.get_or_create(user=user)
        user.last_login = timezone.now()
        user.save(update_fields=["last_login", "updated_at"])
        log_event(
            action=AuditAction.AUTH_LOGIN,
            actor=user,
            target=user,
            request=request,
        )

        profile = student_profile(user) if role == "A1" else professor_profile(user)
        return Response(
            {
                "token": token.key,
                "role": role,
                "role_label": ROLE_LABELS[role],
                "portal": ROLE_PORTALS[role],
                "profile": profile,
                "roles": sorted(codes),
            }
        )
