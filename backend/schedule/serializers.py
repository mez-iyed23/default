"""Serialiseurs M1. Les regles metier vivent dans les services."""
from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from academic_structure.models import AcademicYear, Module
from authentication.models import User

from .constants import CalendarKind, RoomKind, SessionType
from .models import (
    AcademicCalendarEntry,
    ExamSession,
    Room,
    RoomBooking,
    ScheduleSession,
    TeacherAbsence,
    TimetablePublication,
)
from .permissions import _has_attendance_sheet, move_permission

GROUP_LABEL_RE = r"^[A-Za-z0-9_-]{0,16}$"


class RoomSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True, default="")

    class Meta:
        model = Room
        fields = (
            "id", "code", "name", "building", "capacity", "kind", "kind_label",
            "faculty", "department", "department_code", "is_active",
            "maintenance_start", "maintenance_end", "maintenance_reason",
            "under_maintenance_today", "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")

    under_maintenance_today = serializers.SerializerMethodField()

    def get_under_maintenance_today(self, room) -> bool:
        return room.under_maintenance(timezone.localdate())

    def validate(self, attrs):
        start = attrs.get("maintenance_start", getattr(self.instance, "maintenance_start", None))
        end = attrs.get("maintenance_end", getattr(self.instance, "maintenance_end", None))
        if end is not None and start is None:
            raise serializers.ValidationError({"maintenance_start": ["La date de debut de maintenance est obligatoire."]})
        if start and end and end < start:
            raise serializers.ValidationError({"maintenance_end": ["La fin de maintenance doit suivre son debut."]})
        department = attrs.get("department", getattr(self.instance, "department", None))
        faculty = attrs.get("faculty", getattr(self.instance, "faculty", None))
        if department is not None and (faculty is None or department.faculty_id != faculty.pk):
            raise serializers.ValidationError(
                {"department": ["Le departement affectataire doit appartenir a la faculte gestionnaire de la salle."]}
            )
        return attrs


class SessionSummarySerializer(serializers.ModelSerializer):
    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")

    class Meta:
        model = ScheduleSession
        fields = ("id", "date", "start_time", "end_time", "status")


class ScheduleSessionSerializer(serializers.ModelSerializer):
    """Lecture. Expose aussi le contrat attendu par la feuille de presence P3
    (``module``, ``program``, ``level``, ``academic_year``, ``slot``,
    ``session_date`` ; ``id`` = ``timetable_session_id``)."""

    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")
    module_name = serializers.CharField(source="module.name", read_only=True)
    module_code = serializers.CharField(source="module.full_code", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)
    semester_label = serializers.SerializerMethodField()
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)
    group = serializers.SerializerMethodField()
    teacher_name = serializers.SerializerMethodField()
    room_code = serializers.CharField(source="room.code", read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    session_type_label = serializers.CharField(source="get_session_type_display", read_only=True)
    status_label = serializers.SerializerMethodField()
    weekday = serializers.SerializerMethodField()
    is_locked = serializers.BooleanField(read_only=True)
    slot = serializers.CharField(read_only=True)
    session_date = serializers.DateField(source="date", read_only=True)
    original = SessionSummarySerializer(source="original_session", read_only=True)
    active_makeup_id = serializers.SerializerMethodField()
    has_attendance_sheet = serializers.SerializerMethodField()
    can_move = serializers.SerializerMethodField()

    class Meta:
        model = ScheduleSession
        fields = (
            "id", "module", "module_name", "module_code", "program", "program_code",
            "semester", "semester_label", "academic_year", "academic_year_label", "level",
            "group_label", "group", "teacher", "teacher_name", "room", "room_code", "room_name",
            "session_type", "session_type_label", "date", "weekday", "start_time", "end_time",
            "status", "status_label", "is_locked", "notes", "series_id",
            "is_makeup", "is_extra", "extra_reason", "original_session", "original", "active_makeup_id", "makeup_reason", "decision_reason",
            "cancellation_reason", "published_at", "cancelled_at", "revision",
            "has_attendance_sheet", "can_move",
            "slot", "session_date", "created_at", "updated_at",
        )
        read_only_fields = fields

    def get_status_label(self, obj) -> str:
        """Un cours supplementaire en attente n'est pas un rattrapage."""
        if obj.is_extra and obj.status == "REQUESTED":
            return "Cours supplementaire demande"
        return obj.get_status_display()

    def get_semester_label(self, obj) -> str:
        return obj.semester.label or f"S{obj.semester.number}"

    def get_group(self, obj) -> str:
        label = f"{obj.program.code} - niveau {obj.level}"
        return f"{label} - {obj.group_label}" if obj.group_label else label

    def get_teacher_name(self, obj) -> str:
        return obj.teacher.nom_complet or obj.teacher.matricule

    def get_weekday(self, obj) -> int:
        return obj.date.isoweekday()

    def get_has_attendance_sheet(self, obj) -> bool:
        return _has_attendance_sheet(obj)

    def get_can_move(self, obj) -> dict | None:
        """Indication pour le glisser-deposer (le serveur revalide tout au PATCH)."""
        request = self.context.get("request")
        if request is None:
            return None
        cache = self.context.setdefault("_move_cache", {})
        return move_permission(request.user, obj, cache)

    def get_active_makeup_id(self, obj) -> int | None:
        if hasattr(obj, "active_makeup_id"):
            return obj.active_makeup_id
        return obj.makeups.filter(status__in=("DRAFT", "PUBLISHED", "REQUESTED")).values_list("pk", flat=True).first()


class _SlotInputMixin(serializers.Serializer):
    module = serializers.PrimaryKeyRelatedField(
        queryset=Module.objects.select_related("teaching_unit__semester__academic_year", "teaching_unit__program")
    )
    teacher = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all())
    session_type = serializers.ChoiceField(choices=SessionType.choices, default=SessionType.CM)
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    group_label = serializers.RegexField(GROUP_LABEL_RE, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")

    def validate(self, attrs):
        start, end = attrs.get("start_time"), attrs.get("end_time")
        if start is not None and end is not None and end <= start:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        return attrs


class SessionCreateSerializer(_SlotInputMixin):
    repeat_until = serializers.DateField(required=False, allow_null=True)


class SessionUpdateSerializer(_SlotInputMixin):
    change_reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.required = False
            if name not in ("change_reason",):
                field.default = serializers.empty

    def validate(self, attrs):
        instance = self.instance
        start = attrs.get("start_time", getattr(instance, "start_time", None))
        end = attrs.get("end_time", getattr(instance, "end_time", None))
        if start is not None and end is not None and end <= start:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        return attrs


class ConflictCheckSerializer(_SlotInputMixin):
    exclude_session = serializers.IntegerField(required=False, min_value=1)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class ExtraClassCreateSerializer(serializers.Serializer):
    """Demande de cours supplementaire (l'enseignant est l'utilisateur courant)."""

    module = serializers.PrimaryKeyRelatedField(
        queryset=Module.objects.select_related(
            "teaching_unit__semester__academic_year", "teaching_unit__program"
        )
    )
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all())
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    session_type = serializers.ChoiceField(choices=SessionType.choices, default=SessionType.CM)
    group_label = serializers.RegexField(GROUP_LABEL_RE, required=False, allow_blank=True, default="")
    teacher = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True
    )
    reason = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        return attrs


class MakeupSerializer(serializers.Serializer):
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all(), required=False, allow_null=True)
    teacher = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), required=False, allow_null=True)
    reason = serializers.CharField(max_length=255)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class DecisionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=(("APPROVE", "Valider"), ("REJECT", "Refuser")))
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class AvailabilityQuerySerializer(serializers.Serializer):
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all(), required=False)
    min_capacity = serializers.IntegerField(required=False, min_value=1, max_value=32767)
    kind = serializers.ChoiceField(choices=RoomKind.choices, required=False)
    exclude_session = serializers.IntegerField(required=False, min_value=1, max_value=2_147_483_647)


class PublicationSerializer(serializers.ModelSerializer):
    semester_label = serializers.SerializerMethodField()
    program_code = serializers.CharField(source="program.code", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    requested_by_name = serializers.SerializerMethodField()
    decided_by_name = serializers.SerializerMethodField()
    session_count = serializers.SerializerMethodField()

    class Meta:
        model = TimetablePublication
        fields = (
            "id", "semester", "semester_label", "program", "program_code", "status", "status_label",
            "workflow", "session_count", "published_count", "comment", "requested_by",
            "requested_by_name", "decided_by", "decided_by_name", "decided_at", "decision_reason",
            "created_at",
        )
        read_only_fields = fields

    def get_semester_label(self, obj) -> str:
        return str(obj.semester)

    def get_requested_by_name(self, obj) -> str:
        return obj.requested_by.nom_complet or obj.requested_by.matricule

    def get_decided_by_name(self, obj) -> str:
        return (obj.decided_by.nom_complet or obj.decided_by.matricule) if obj.decided_by else ""

    def get_session_count(self, obj) -> int:
        return len(obj.session_ids or [])


class PublicationRequestSerializer(serializers.Serializer):
    semester = serializers.IntegerField(min_value=1, max_value=2_147_483_647)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class CalendarEntrySerializer(serializers.ModelSerializer):
    """CDC M1 : periode du calendrier academique (lecture)."""

    kind_label = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = AcademicCalendarEntry
        fields = (
            "id", "academic_year", "kind", "kind_label", "label",
            "start_date", "end_date", "blocks_sessions", "notes",
            "created_by", "created_at", "updated_at",
        )
        read_only_fields = fields


class CalendarEntryWriteSerializer(serializers.Serializer):
    academic_year = serializers.PrimaryKeyRelatedField(
        queryset=AcademicYear.objects.all(), required=False
    )
    kind = serializers.ChoiceField(choices=CalendarKind.values, required=False)
    label = serializers.CharField(max_length=120, required=False, allow_blank=True)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    blocks_sessions = serializers.BooleanField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=255)


class TeacherAbsenceSerializer(serializers.ModelSerializer):
    """CDC M3 : absence enseignant (lecture)."""

    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    teacher_name = serializers.SerializerMethodField()
    session_detail = serializers.SerializerMethodField()

    class Meta:
        model = TeacherAbsence
        fields = (
            "id", "session", "teacher", "teacher_name", "kind", "kind_label",
            "status", "status_label", "reason", "detected_at", "regularized_at",
            "decided_by", "decided_at", "decision_reason", "session_detail",
            "created_at", "updated_at",
        )
        read_only_fields = fields

    def get_teacher_name(self, absence) -> str:
        return absence.teacher.nom_complet or absence.teacher.matricule

    def get_session_detail(self, absence) -> dict:
        session = absence.session
        return {
            "id": session.pk,
            "date": session.date.isoformat(),
            "start_time": session.start_time.strftime("%H:%M"),
            "end_time": session.end_time.strftime("%H:%M"),
            "module": session.module.name,
            "session_type": session.session_type,
            "room": session.room.code,
            "program": session.program.code,
            "level": session.level,
            "group_label": session.group_label,
            "status": session.status,
        }


class AbsenceReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class AbsenceDecisionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=(("CONFIRM", "Confirmer"), ("CLEAR", "Lever")))
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")


class ExamSessionSerializer(serializers.ModelSerializer):
    """Lecture d'une seance d'examen (EMD)."""

    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")
    module_name = serializers.CharField(source="module.name", read_only=True)
    module_code = serializers.CharField(source="module.full_code", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)
    room_code = serializers.CharField(source="room.code", read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    group = serializers.SerializerMethodField()

    class Meta:
        model = ExamSession
        fields = (
            "id", "academic_year", "academic_year_label", "module", "module_name", "module_code",
            "program", "program_code", "program_name", "level", "group", "date",
            "start_time", "end_time", "room", "room_code", "room_name", "status", "status_label",
            "notes", "published_at", "created_at", "updated_at",
        )
        read_only_fields = fields

    def get_group(self, obj) -> str:
        return f"{obj.program.code} - niveau {obj.level}"


class ExamCreateSerializer(serializers.Serializer):
    module = serializers.PrimaryKeyRelatedField(
        queryset=Module.objects.select_related("teaching_unit__semester__academic_year", "teaching_unit__program")
    )
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all())
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    notes = serializers.CharField(required=False, allow_blank=True, max_length=255, default="")

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        return attrs


class ExamUpdateSerializer(serializers.Serializer):
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all(), required=False)
    date = serializers.DateField(required=False)
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate(self, attrs):
        instance = self.instance
        start = attrs.get("start_time", getattr(instance, "start_time", None))
        end = attrs.get("end_time", getattr(instance, "end_time", None))
        if start is not None and end is not None and end <= start:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        return attrs


class RoomBookingSerializer(serializers.ModelSerializer):
    """Lecture d'une reservation directe de salle."""

    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")
    room_code = serializers.CharField(source="room.code", read_only=True)
    room_name = serializers.CharField(source="room.name", read_only=True)
    teacher_name = serializers.SerializerMethodField()
    teacher_matricule = serializers.CharField(source="teacher.matricule", read_only=True)
    module_name = serializers.CharField(source="module.name", read_only=True, default="")
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = RoomBooking
        fields = (
            "id", "room", "room_code", "room_name", "teacher", "teacher_name",
            "teacher_matricule", "module", "module_name", "course_label", "date",
            "start_time", "end_time", "status", "status_label", "created_at",
        )
        read_only_fields = fields

    def get_teacher_name(self, obj) -> str:
        return str(getattr(obj.teacher, "nom_complet", "") or obj.teacher.matricule)


class RoomBookingCreateSerializer(serializers.Serializer):
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all())
    module = serializers.PrimaryKeyRelatedField(
        queryset=Module.objects.filter(is_active=True), required=False, allow_null=True
    )
    course_label = serializers.CharField(required=False, allow_blank=True, max_length=150, default="")
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        if not attrs.get("module") and not (attrs.get("course_label") or "").strip():
            raise serializers.ValidationError(
                {"course_label": "Indiquez le cours ou la seance concernee par la reservation."}
            )
        return attrs


class ExamConflictQuerySerializer(serializers.Serializer):
    module = serializers.PrimaryKeyRelatedField(queryset=Module.objects.all())
    room = serializers.PrimaryKeyRelatedField(queryset=Room.objects.all())
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    exclude_exam = serializers.IntegerField(required=False, min_value=1)

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": "L'heure de fin doit etre posterieure a l'heure de debut."}
            )
        return attrs
