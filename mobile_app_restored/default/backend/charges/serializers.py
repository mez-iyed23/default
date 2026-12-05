"""Serialiseurs M0 : lecture des campagnes, fiches, propositions et saisie."""
from __future__ import annotations

from rest_framework import serializers

from django.contrib.auth import get_user_model

from academic_structure.models import AcademicYear, Department, Module

from .models import (
    CampaignStatus,
    ChargeProposal,
    ProposalSource,
    ProposalStatus,
    TeacherWish,
    TeachingNeed,
    WishCampaign,
    WishChoice,
    WishStatus,
)


class CampaignSerializer(serializers.ModelSerializer):
    department_code = serializers.CharField(source="department.code", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)
    academic_year_label = serializers.CharField(source="academic_year.label", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    submitted_count = serializers.SerializerMethodField()
    teacher_count = serializers.SerializerMethodField()

    class Meta:
        model = WishCampaign
        fields = (
            "id", "title", "department", "department_code", "department_name",
            "academic_year", "academic_year_label", "opens_at", "closes_at",
            "status", "status_label", "reminder_sent_at", "closed_at",
            "created_at", "submitted_count", "teacher_count",
        )
        read_only_fields = fields

    def get_submitted_count(self, campaign) -> int:
        return campaign.wishes.filter(status=WishStatus.SUBMITTED).count()

    def get_teacher_count(self, campaign) -> int:
        from .services import department_teachers

        return department_teachers(campaign.department).count()


class CampaignWriteSerializer(serializers.Serializer):
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all())
    academic_year = serializers.PrimaryKeyRelatedField(queryset=AcademicYear.objects.all())
    title = serializers.CharField(max_length=120)
    opens_at = serializers.DateTimeField()
    closes_at = serializers.DateTimeField()


class NeedSerializer(serializers.ModelSerializer):
    module_name = serializers.CharField(source="module.name", read_only=True)
    module_code = serializers.CharField(source="module.code", read_only=True)

    class Meta:
        model = TeachingNeed
        fields = ("id", "campaign", "module", "module_code", "module_name", "session_type", "weekly_sessions")
        read_only_fields = ("campaign", "module_code", "module_name")


class NeedWriteSerializer(serializers.Serializer):
    module = serializers.PrimaryKeyRelatedField(queryset=Module.objects.filter(is_active=True))
    session_type = serializers.CharField(max_length=2)
    weekly_sessions = serializers.IntegerField(min_value=1, default=1, required=False)


class ChoiceSerializer(serializers.ModelSerializer):
    module_code = serializers.CharField(source="module.code", read_only=True)
    module_name = serializers.CharField(source="module.name", read_only=True)
    program = serializers.CharField(source="module.teaching_unit.program.code", read_only=True)

    class Meta:
        model = WishChoice
        fields = ("id", "module", "module_code", "module_name", "program",
                  "rank", "session_type", "weekly_sessions")
        read_only_fields = fields


class ChoiceWriteSerializer(serializers.Serializer):
    module = serializers.PrimaryKeyRelatedField(queryset=Module.objects.filter(is_active=True))
    rank = serializers.IntegerField(min_value=1, max_value=10, required=False)
    session_type = serializers.ChoiceField(choices=["CM", "TD", "TP"], default="CM")
    weekly_sessions = serializers.IntegerField(min_value=1, max_value=10, default=1)


class WishSheetSerializer(serializers.ModelSerializer):
    teacher_name = serializers.CharField(source="teacher.nom_complet", read_only=True)
    teacher_matricule = serializers.CharField(source="teacher.matricule", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    choices = ChoiceSerializer(many=True, read_only=True)
    campaign_title = serializers.CharField(source="campaign.title", read_only=True)

    class Meta:
        model = TeacherWish
        fields = (
            "id", "campaign", "campaign_title", "teacher", "teacher_name", "teacher_matricule",
            "status", "status_label", "submitted_at", "preferred_slots", "unavailable_slots",
            "choices", "updated_at",
        )
        read_only_fields = fields


class WishWriteSerializer(serializers.Serializer):
    choices = ChoiceWriteSerializer(many=True)
    preferred_slots = serializers.ListField(child=serializers.CharField(max_length=64), required=False, default=list)
    unavailable_slots = serializers.ListField(child=serializers.CharField(max_length=64), required=False, default=list)
    submit = serializers.BooleanField(default=False)


class ProposalSerializer(serializers.ModelSerializer):
    module_name = serializers.CharField(source="module.name", read_only=True)
    module_code = serializers.CharField(source="module.code", read_only=True)
    teacher_name = serializers.CharField(source="teacher.nom_complet", read_only=True)
    teacher_matricule = serializers.CharField(source="teacher.matricule", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    source_label = serializers.CharField(source="get_source_display", read_only=True)
    teaching_assignment = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ChargeProposal
        fields = (
            "id", "campaign", "module", "module_code", "module_name", "teacher", "teacher_name",
            "teacher_matricule", "session_type", "weekly_sessions", "source", "source_label",
            "status", "status_label", "rank_used", "decided_at", "teaching_assignment",
        )
        read_only_fields = fields


class ProposalAdjustSerializer(serializers.Serializer):
    teacher = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True), required=False
    )
    weekly_sessions = serializers.IntegerField(min_value=1, required=False)


class DirectAssignmentSerializer(serializers.Serializer):
    module = serializers.PrimaryKeyRelatedField(queryset=Module.objects.filter(is_active=True))
    session_type = serializers.ChoiceField(choices=["CM", "TD", "TP"], default="CM")
    weekly_sessions = serializers.IntegerField(min_value=1, max_value=10, default=1)
    teacher = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.filter(is_active=True))


class ConfirmSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, default=list)


__all__ = [
    "CampaignSerializer", "CampaignWriteSerializer", "NeedSerializer", "NeedWriteSerializer",
    "ChoiceSerializer", "WishSheetSerializer", "WishWriteSerializer", "ProposalSerializer",
    "ProposalAdjustSerializer", "DirectAssignmentSerializer", "ConfirmSerializer",
    "CampaignStatus", "ProposalSource", "ProposalStatus",
]
