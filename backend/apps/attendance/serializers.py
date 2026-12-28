from rest_framework import serializers
from .models import AttendanceCorrectionRequest, AttendanceRecord


class AttendanceRecordSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    roll_number = serializers.IntegerField(source="student.roll_number", read_only=True)
    section_label = serializers.SerializerMethodField()
    marked_by_name = serializers.SerializerMethodField()
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceRecord
        fields = "__all__"
        read_only_fields = ["id", "school", "marked_by", "updated_by", "version", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)

    def get_marked_by_name(self, obj):
        return obj.marked_by.get_full_name() if obj.marked_by else ""

    def get_updated_by_name(self, obj):
        return obj.updated_by.get_full_name() if obj.updated_by else ""


class AttendanceCorrectionRequestSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="record.student.full_name", read_only=True)
    student_code = serializers.CharField(source="record.student.student_code", read_only=True)
    attendance_date = serializers.DateField(source="record.date", read_only=True)
    section_label = serializers.SerializerMethodField()
    requested_by_name = serializers.SerializerMethodField()
    reviewed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceCorrectionRequest
        fields = "__all__"
        read_only_fields = [
            "id", "school", "requested_by", "current_status",
            "review_status", "reviewed_by", "reviewed_at", "created_at", "updated_at",
        ]

    def get_section_label(self, obj):
        return str(obj.record.section)

    def get_requested_by_name(self, obj):
        return obj.requested_by.get_full_name()

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.get_full_name() if obj.reviewed_by else ""
