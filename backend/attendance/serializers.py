"""Serialiseurs DRF du module presences.

Les relations exposees sont celles du socle P1 : ``module`` et ``program``
(academic_structure), ``academic_year``, ``level`` et ``slot`` pour identifier
le groupe et le creneau. Aucun identifiant de groupe invente.
"""
from __future__ import annotations

from academic_structure.models import AcademicYear, Module, Program
from rest_framework import serializers

from .models import (
    AbsenceCounter,
    AttendanceAlert,
    AttendanceRecord,
    AttendanceSession,
    ExclusionCase,
    Justification,
    ProgresSync,
)
from .permissions import display_name


class AttendanceSessionSerializer(serializers.ModelSerializer):
    group_id = serializers.IntegerField(read_only=True)
    group_label = serializers.CharField(read_only=True)
    module_label = serializers.CharField(read_only=True)
    teacher_name = serializers.SerializerMethodField()
    is_open = serializers.BooleanField(read_only=True)
    qr_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = AttendanceSession
        fields = (
            "id",
            "module",
            "module_label",
            "program",
            "group_id",
            "group_label",
            "level",
            "academic_year",
            "slot",
            "timetable_session_id",
            "session_type",
            "teacher",
            "teacher_name",
            "method",
            "status",
            "session_date",
            "is_open",
            "qr_active",
            "closed_at",
            "created_at",
        )
        read_only_fields = ("teacher", "status", "closed_at", "created_at")

    def get_teacher_name(self, obj) -> str:
        return display_name(obj.teacher)


class SessionCreateSerializer(serializers.Serializer):
    """Ouverture d'une feuille : module P1 + groupe (parcours, niveau, annee)."""

    module = serializers.PrimaryKeyRelatedField(
        queryset=Module.objects.select_related("teaching_unit__program")
    )
    #: Optionnel : par defaut, le parcours du module (seul parcours valide).
    program = serializers.PrimaryKeyRelatedField(
        queryset=Program.objects.select_related("department"), required=False
    )
    academic_year = serializers.PrimaryKeyRelatedField(
        queryset=AcademicYear.objects.all(), required=False, allow_null=True
    )
    level = serializers.IntegerField(min_value=1, max_value=8, required=False, default=1)
    slot = serializers.CharField(required=False, allow_blank=True, max_length=32, default="")
    session_date = serializers.DateField(required=False)
    method = serializers.ChoiceField(
        choices=["MANUAL", "QR"], required=False, default="MANUAL"
    )
    timetable_session_id = serializers.IntegerField(
        required=False, allow_null=True, min_value=1
    )
    session_type = serializers.ChoiceField(
        choices=["CM", "TD", "TP"], required=False, allow_blank=True, default=""
    )
    student_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, allow_empty=False
    )

    def validate(self, attrs):
        module = attrs.get("module")
        program = attrs.get("program")
        if module is not None and program is None:
            program = attrs["program"] = module.teaching_unit.program
        if program and module and module.teaching_unit.program_id != program.pk:
            raise serializers.ValidationError(
                {
                    "module": (
                        "Ce module appartient a un autre parcours que celui du groupe."
                    )
                }
            )
        return attrs


class AttendanceRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttendanceRecord
        fields = (
            "id",
            "attendance_session",
            "student",
            "matricule",
            "student_name",
            "status",
            "method",
            "absence_state",
            "marked_at",
        )
        read_only_fields = fields


class MarkSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(required=False)
    matricule = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(
        choices=["PRESENT", "ABSENT"], required=False, default="PRESENT"
    )

    def validate(self, attrs):
        if not attrs.get("student_id") and not (attrs.get("matricule") or "").strip():
            raise serializers.ValidationError(
                {"detail": "Fournir le matricule ou l'identifiant de l'etudiant."}
            )
        return attrs


class BulkMarkSerializer(serializers.Serializer):
    records = MarkSerializer(many=True)


class QrScanSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=200)


class JustificationSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    matricule = serializers.CharField(source="record.matricule", read_only=True)
    module_id = serializers.IntegerField(
        source="record.attendance_session.module_id", read_only=True
    )
    module_label = serializers.CharField(
        source="record.attendance_session.module_label", read_only=True
    )
    group_label = serializers.CharField(
        source="record.attendance_session.group_label", read_only=True
    )
    session_date = serializers.DateField(
        source="record.attendance_session.session_date", read_only=True
    )
    timeline = serializers.SerializerMethodField()

    class Meta:
        model = Justification
        fields = (
            "id",
            "record",
            "student",
            "student_name",
            "matricule",
            "module_id",
            "module_label",
            "group_label",
            "session_date",
            "reason",
            "original_filename",
            "status",
            "submitted_at",
            "deadline_at",
            "decided_at",
            "decided_by",
            "rejection_reason",
            "timeline",
        )
        read_only_fields = fields

    def get_student_name(self, obj) -> str:
        return obj.record.student_name or display_name(obj.student)

    def get_timeline(self, obj) -> list[dict]:
        """W2 : chronologie horodatee du circuit du justificatif."""
        record = obj.record
        session = record.attendance_session
        return [
            {
                "etape": "ABSENCE_ENREGISTREE",
                "libelle": "Absence enregistrée",
                "horodatage": record.marked_at,
                "acteur": display_name(session.teacher),
                "fait": True,
            },
            {
                "etape": "JUSTIFICATIF_DEPOSE",
                "libelle": "Justificatif déposé",
                "horodatage": obj.submitted_at,
                "acteur": display_name(obj.student),
                "fait": True,
            },
            {
                "etape": "DECISION_N1",
                "libelle": "Décision N1",
                "horodatage": obj.decided_at,
                "acteur": display_name(obj.decided_by),
                "fait": obj.decided_at is not None,
                "statut": obj.status,
            },
        ]


class DecisionSerializer(serializers.Serializer):
    action = serializers.CharField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class ReportDecisionSerializer(serializers.Serializer):
    item_type = serializers.ChoiceField(choices=["alert", "justification"])
    item_id = serializers.IntegerField(min_value=1)
    action = serializers.CharField()
    reason = serializers.CharField(required=False, allow_blank=True, max_length=2000)


class AbsenceCounterSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    module_label = serializers.CharField(read_only=True)
    threshold_value = serializers.SerializerMethodField()
    threshold_reached = serializers.SerializerMethodField()
    counts_toward_threshold = serializers.SerializerMethodField()

    class Meta:
        model = AbsenceCounter
        fields = (
            "id",
            "student",
            "student_name",
            "module",
            "module_label",
            "program",
            "total_sessions",
            "present_count",
            "absent_count",
            "justified_count",
            "unjustified_count",
            "counted_unjustified_count",
            "pending_count",
            "attendance_rate",
            "absence_rate",
            "threshold_value",
            "threshold_reached",
            "counts_toward_threshold",
            "updated_at",
        )
        read_only_fields = fields

    def get_student_name(self, obj) -> str:
        return display_name(obj.student)

    def _policy(self, obj):
        # Un reglage par module, memorise pour toute la liste (pas de N+1).
        cache = getattr(self, "_policy_cache", None)
        if cache is None:
            cache = self._policy_cache = {}
        if obj.module_id not in cache:
            from .services.policy import policy_for

            cache[obj.module_id] = policy_for(obj.module_id)
        return cache[obj.module_id]

    def get_threshold_value(self, obj) -> int:
        return self._policy(obj).threshold

    def get_threshold_reached(self, obj) -> bool:
        policy = self._policy(obj)
        return policy.counts_toward_threshold and obj.counted_unjustified_count >= policy.threshold

    def get_counts_toward_threshold(self, obj) -> bool:
        return self._policy(obj).counts_toward_threshold


class AttendanceAlertSerializer(serializers.ModelSerializer):
    module_label = serializers.CharField(read_only=True)
    student_name = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceAlert
        fields = (
            "id",
            "student",
            "student_name",
            "module",
            "module_label",
            "level",
            "audience",
            "unjustified_count",
            "justified_count",
            "threshold_value",
            "message",
            "notification_reference",
            "delivered",
            "review_status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "review_reason",
            "created_at",
        )
        read_only_fields = fields

    def get_student_name(self, obj) -> str:
        return display_name(obj.student)

    def get_reviewed_by_name(self, obj) -> str:
        return display_name(obj.reviewed_by)


class ExclusionCaseSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    student_matricule = serializers.CharField(source="student.matricule", read_only=True, default="")
    module_label = serializers.CharField(read_only=True)
    proposed_by_name = serializers.SerializerMethodField()
    decided_by_name = serializers.SerializerMethodField()
    attendance_history = serializers.SerializerMethodField()

    class Meta:
        model = ExclusionCase
        fields = (
            "id",
            "reference",
            "student",
            "student_name",
            "student_matricule",
            "module",
            "module_label",
            "group_label",
            "status",
            "reason",
            "proposed_by",
            "proposed_by_name",
            "proposed_at",
            "total_sessions",
            "absent_count",
            "justified_count",
            "unjustified_count",
            "attendance_rate",
            "decided_by",
            "decided_by_name",
            "decided_at",
            "attendance_history",
            "decision_reason",
            "verification_token",
            "created_at",
        )
        read_only_fields = (
            "status",
            "proposed_by",
            "proposed_at",
            "decided_by",
            "decided_at",
            "decision_reason",
            "reference",
            "verification_token",
            "total_sessions",
            "absent_count",
            "justified_count",
            "unjustified_count",
            "attendance_rate",
            "created_at",
        )

    def get_student_name(self, obj) -> str:
        return display_name(obj.student)

    def get_proposed_by_name(self, obj) -> str:
        return display_name(obj.proposed_by)

    def get_decided_by_name(self, obj) -> str:
        return display_name(obj.decided_by)

    def get_attendance_history(self, obj) -> list[dict]:
        """Historique reel (date, creneau, statut) joint au dossier."""
        from .services.exclusion import attendance_history

        return attendance_history(student_id=obj.student_id, module_id=obj.module_id)


class ExclusionCreateSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)
    module_id = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(max_length=2000)
    group_label = serializers.CharField(required=False, allow_blank=True, max_length=150)


class ProgresSyncSerializer(serializers.ModelSerializer):
    matricule = serializers.CharField(source="record.matricule", read_only=True)
    module_id = serializers.IntegerField(
        source="record.attendance_session.module_id", read_only=True
    )

    class Meta:
        model = ProgresSync
        fields = (
            "id",
            "record",
            "matricule",
            "module_id",
            "idempotency_key",
            "status",
            "attempts",
            "last_error",
            "external_id",
            "next_attempt_at",
            "sent_at",
            "updated_at",
        )
        read_only_fields = fields


class ModuleAbsencePolicySerializer(serializers.Serializer):
    """RG-11 / RG-12 : reglage N1 du comptage des absences d'un module."""

    counts_toward_threshold = serializers.BooleanField(required=False)
    cm_counted = serializers.BooleanField(required=False)
    threshold = serializers.IntegerField(required=False, min_value=1, max_value=100)
