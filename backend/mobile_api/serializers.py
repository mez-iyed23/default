"""Représentations compactes partagées par les vues mobiles."""

from __future__ import annotations

from rest_framework import serializers

from schedule.constants import SessionType


class MobileLoginSerializer(serializers.Serializer):
    """Connexion du portail mobile : identifiants + espace choisi.

    ``portal`` est facultatif mais, lorsqu'il est fourni, le compte doit
    réellement détenir le rôle correspondant (A1 étudiant / A2 enseignant).
    """

    matricule = serializers.CharField(max_length=32)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    portal = serializers.ChoiceField(
        choices=("student", "professor"), required=False, allow_blank=True
    )


def compact_session(session) -> dict:
    """Séance d'emploi du temps au format attendu par l'app Flutter."""
    return {
        "id": session.pk,
        "module": session.module_id,
        "module_name": session.module.name,
        "module_code": session.module.code,
        "teacher_name": session.teacher.nom_complet if session.teacher else "",
        "room_code": session.room.code if session.room else "",
        "room_name": session.room.name if session.room else "",
        "group": session.group_label,
        "group_label": session.group_label,
        "level": session.level,
        "date": session.date,
        "session_date": session.date,
        "start_time": session.start_time.strftime("%H:%M"),
        "end_time": session.end_time.strftime("%H:%M"),
        "session_type": session.session_type,
        "session_type_label": session.get_session_type_display(),
        "is_exam": session.session_type == SessionType.EMD
        or "examen" in f"{session.notes}".lower(),
        "status": session.status,
        "status_label": session.get_status_display(),
        "notes": session.notes,
        "cancellation_reason": session.cancellation_reason,
    }
