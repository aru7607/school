from rest_framework import serializers
from .models import (
    AuditLog,
    IntegrationConfig,
    NotificationDeliveryLog,
    PlatformConfig,
    PrivacyRequest,
    School,
    SubscriptionPlan,
)


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    school_count = serializers.SerializerMethodField()

    class Meta:
        model = SubscriptionPlan
        fields = "__all__"

    def get_school_count(self, obj):
        return obj.schools.count()


class SchoolSerializer(serializers.ModelSerializer):
    subscription_plan_name = serializers.CharField(source="subscription_plan.name", read_only=True)
    user_count = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = School
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_user_count(self, obj):
        return obj.users.count()

    def get_student_count(self, obj):
        return obj.academics_student_set.filter(status="ACTIVE").count()


class PlatformConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformConfig
        fields = "__all__"


class IntegrationConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = IntegrationConfig
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"
        read_only_fields = ["id", "created_at", "updated_at"]


class PrivacyRequestSerializer(serializers.ModelSerializer):
    requester_email = serializers.CharField(source="requester.email", read_only=True)
    requester_name = serializers.SerializerMethodField()

    class Meta:
        model = PrivacyRequest
        fields = "__all__"
        read_only_fields = ["id", "school", "requester", "status", "reviewed_by", "resolved_at", "created_at", "updated_at"]

    def get_requester_name(self, obj):
        return obj.requester.get_full_name() or obj.requester.email


class NotificationDeliveryLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationDeliveryLog
        fields = "__all__"
