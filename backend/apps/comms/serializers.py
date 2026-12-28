from rest_framework import serializers
from apps.core.permissions import validate_upload_file
from .models import (
    CommunityChannel,
    CommunityMessage,
    Complaint,
    ComplaintComment,
    ComplaintStatusHistory,
    MessageReport,
    Notice,
    Notification,
    Poll,
    PollOption,
    SchoolEvent,
)


class NoticeSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()
    approved_by_name = serializers.SerializerMethodField()
    target_section_label = serializers.SerializerMethodField()

    class Meta:
        model = Notice
        fields = "__all__"
        read_only_fields = ["id", "school", "created_by", "approved_by", "created_at", "updated_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else ""

    def get_approved_by_name(self, obj):
        return obj.approved_by.get_full_name() if obj.approved_by else ""

    def get_target_section_label(self, obj):
        return str(obj.target_section) if obj.target_section else ""

    def validate_attachment(self, value):
        return validate_upload_file(value)


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = "__all__"
        read_only_fields = ["id", "school", "recipient", "created_at", "updated_at"]


class SchoolEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolEvent
        fields = "__all__"
        read_only_fields = ["id", "school", "created_by", "created_at", "updated_at"]


class ComplaintCommentSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    author_role = serializers.CharField(source="author.role", read_only=True)

    class Meta:
        model = ComplaintComment
        fields = "__all__"
        read_only_fields = ["id", "school", "author", "created_at", "updated_at"]

    def get_author_name(self, obj):
        return obj.author.get_full_name()


class ComplaintStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ComplaintStatusHistory
        fields = "__all__"

    def get_changed_by_name(self, obj):
        return obj.changed_by.get_full_name() if obj.changed_by else "System"


class ComplaintSerializer(serializers.ModelSerializer):
    submitted_by_name = serializers.SerializerMethodField()
    submitted_by_role = serializers.CharField(source="submitted_by.role", read_only=True)
    assigned_to_name = serializers.SerializerMethodField()
    comments = ComplaintCommentSerializer(many=True, read_only=True)
    status_history = ComplaintStatusHistorySerializer(many=True, read_only=True)

    class Meta:
        model = Complaint
        fields = "__all__"
        read_only_fields = ["id", "school", "submitted_by", "status", "assigned_to", "created_at", "updated_at"]

    def get_submitted_by_name(self, obj):
        return obj.submitted_by.get_full_name()

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.get_full_name() if obj.assigned_to else ""

    def validate_attachment(self, value):
        return validate_upload_file(value)


class PollOptionSerializer(serializers.ModelSerializer):
    vote_count = serializers.SerializerMethodField()

    class Meta:
        model = PollOption
        fields = ["id", "text", "order", "vote_count"]

    def get_vote_count(self, obj):
        return obj.votes.count()


class PollSerializer(serializers.ModelSerializer):
    options = PollOptionSerializer(many=True, read_only=True)
    option_texts = serializers.ListField(
        child=serializers.CharField(max_length=160), write_only=True, required=False
    )
    total_votes = serializers.SerializerMethodField()
    user_voted_option_id = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    target_section_label = serializers.SerializerMethodField()

    class Meta:
        model = Poll
        fields = "__all__"
        read_only_fields = ["id", "school", "created_by", "created_at", "updated_at"]

    def get_total_votes(self, obj):
        return obj.votes.count()

    def get_user_voted_option_id(self, obj):
        req = self.context.get("request")
        if not req or not req.user.is_authenticated:
            return None
        v = obj.votes.filter(voter=req.user).first()
        return str(v.option_id) if v else None

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else ""

    def get_target_section_label(self, obj):
        return str(obj.target_section) if obj.target_section else ""

    def create(self, validated_data):
        texts = validated_data.pop("option_texts", [])
        poll = super().create(validated_data)
        for i, txt in enumerate(texts):
            if txt.strip():
                PollOption.objects.create(school=poll.school, poll=poll, text=txt.strip(), order=i)
        return poll


class CommunityChannelSerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = CommunityChannel
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)

    def get_message_count(self, obj):
        return obj.messages.filter(is_deleted=False).count()


class CommunityMessageSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    author_role = serializers.CharField(source="author.role", read_only=True)
    report_count = serializers.SerializerMethodField()

    class Meta:
        model = CommunityMessage
        fields = "__all__"
        read_only_fields = ["id", "school", "author", "is_deleted", "deleted_by", "deletion_reason", "created_at", "updated_at"]

    def get_author_name(self, obj):
        return obj.author.get_full_name()

    def get_report_count(self, obj):
        return obj.reports.count()


class MessageReportSerializer(serializers.ModelSerializer):
    reported_by_name = serializers.SerializerMethodField()
    message_preview = serializers.CharField(source="message.body", read_only=True)

    class Meta:
        model = MessageReport
        fields = "__all__"
        read_only_fields = ["id", "school", "reported_by", "status", "created_at", "updated_at"]

    def get_reported_by_name(self, obj):
        return obj.reported_by.get_full_name()
