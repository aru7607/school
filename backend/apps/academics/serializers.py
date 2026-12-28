from django.db.models import Avg
from rest_framework import serializers

from apps.core.permissions import validate_upload_file

from .models import (
    AcademicTarget,
    AcademicYear,
    ClassLevel,
    ClassSubject,
    Examination,
    ExamSubject,
    Homework,
    HomeworkSubmission,
    ImportJob,
    Mark,
    ParentStudentLink,
    Section,
    Student,
    StudentClassHistory,
    Subject,
    SyllabusItem,
    TimetableEntry,
)


class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class ClassLevelSerializer(serializers.ModelSerializer):
    section_count = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = ClassLevel
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_count(self, obj):
        return obj.sections.count()

    def get_student_count(self, obj):
        return Student.objects.filter(section__class_level=obj, status="ACTIVE").count()


class SectionSerializer(serializers.ModelSerializer):
    class_level_name = serializers.CharField(source="class_level.name", read_only=True)
    class_teacher_name = serializers.SerializerMethodField()
    label = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_class_teacher_name(self, obj):
        return obj.class_teacher.user.get_full_name() if obj.class_teacher else ""

    def get_label(self, obj):
        return f"{obj.class_level.name} - {obj.name}"

    def get_student_count(self, obj):
        return obj.students.filter(status="ACTIVE").count()


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class ClassSubjectSerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    teacher_name = serializers.SerializerMethodField()

    class Meta:
        model = ClassSubject
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)

    def get_teacher_name(self, obj):
        return obj.teacher.user.get_full_name() if obj.teacher else ""


class StudentClassHistorySerializer(serializers.ModelSerializer):
    from_section_label = serializers.SerializerMethodField()
    to_section_label = serializers.SerializerMethodField()
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = StudentClassHistory
        fields = "__all__"

    def get_from_section_label(self, obj):
        return str(obj.from_section) if obj.from_section else "Initial Admission"

    def get_to_section_label(self, obj):
        return str(obj.to_section)

    def get_changed_by_name(self, obj):
        return obj.changed_by.get_full_name() if obj.changed_by else "System"


class StudentSerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    class_level_name = serializers.CharField(source="section.class_level.name", read_only=True)
    class_level_id = serializers.UUIDField(source="section.class_level_id", read_only=True)
    attendance_percentage = serializers.SerializerMethodField()
    transport_assignment = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return f"{obj.section.class_level.name} - {obj.section.name}"

    def get_attendance_percentage(self, obj):
        annotated = getattr(obj, "att_pct", None)
        if annotated is not None:
            return round(float(annotated), 1)
        qs = obj.attendance_records.all()
        total = qs.count()
        if not total:
            return None
        present = qs.filter(status__in=["PRESENT", "LATE"]).count()
        return round((present / total) * 100, 1)

    def get_transport_assignment(self, obj):
        assign = obj.transport_assignments.select_related("route", "bus", "stop").filter(is_active=True).first()
        if not assign:
            return None
        return {
            "bus_id": str(assign.bus_id) if assign.bus_id else None,
            "bus_number": assign.bus.bus_number if assign.bus else None,
            "route_name": assign.route.name if assign.route else None,
            "stop_name": assign.stop.name if assign.stop else None,
        }


class TimetableEntrySerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    teacher_name = serializers.SerializerMethodField()
    day_label = serializers.CharField(source="get_day_of_week_display", read_only=True)

    class Meta:
        model = TimetableEntry
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)

    def get_teacher_name(self, obj):
        return obj.teacher.user.get_full_name() if obj.teacher else ""


class HomeworkSerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    teacher_name = serializers.SerializerMethodField()
    submission_count = serializers.SerializerMethodField()

    class Meta:
        model = Homework
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)

    def get_teacher_name(self, obj):
        return obj.teacher.user.get_full_name() if obj.teacher else ""

    def get_submission_count(self, obj):
        return obj.submissions.count()

    def validate_attachment(self, value):
        return validate_upload_file(value)


class HomeworkSubmissionSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)

    class Meta:
        model = HomeworkSubmission
        fields = "__all__"
        read_only_fields = ["id", "school", "submitted_at", "created_at", "updated_at"]

    def validate_attachment(self, value):
        return validate_upload_file(value)


class ExaminationSerializer(serializers.ModelSerializer):
    subject_count = serializers.SerializerMethodField()
    average_score = serializers.SerializerMethodField()

    class Meta:
        model = Examination
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_subject_count(self, obj):
        return obj.exam_subjects.count()

    def get_average_score(self, obj):
        avg = Mark.objects.filter(exam_subject__examination=obj, is_absent=False).aggregate(a=Avg("marks_obtained"))["a"]
        return round(float(avg), 1) if avg is not None else None


class ExamSubjectSerializer(serializers.ModelSerializer):
    examination_name = serializers.CharField(source="examination.name", read_only=True)
    section_label = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    marks_count = serializers.SerializerMethodField()

    class Meta:
        model = ExamSubject
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)

    def get_marks_count(self, obj):
        return obj.marks.count()


class MarkSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    subject_name = serializers.CharField(source="exam_subject.subject.name", read_only=True)
    examination_name = serializers.CharField(source="exam_subject.examination.name", read_only=True)
    max_marks = serializers.DecimalField(source="exam_subject.max_marks", max_digits=6, decimal_places=2, read_only=True)
    pass_marks = serializers.DecimalField(source="exam_subject.pass_marks", max_digits=6, decimal_places=2, read_only=True)
    percentage = serializers.SerializerMethodField()
    grade = serializers.SerializerMethodField()

    class Meta:
        model = Mark
        fields = "__all__"
        read_only_fields = ["id", "school", "entered_by", "created_at", "updated_at"]

    def get_percentage(self, obj):
        if obj.is_absent or not obj.exam_subject.max_marks:
            return 0
        return round(float(obj.marks_obtained / obj.exam_subject.max_marks * 100), 1)

    def get_grade(self, obj):
        if obj.is_absent:
            return "AB"
        pct = self.get_percentage(obj)
        if pct >= 90:
            return "A+"
        if pct >= 80:
            return "A"
        if pct >= 70:
            return "B+"
        if pct >= 60:
            return "B"
        if pct >= 50:
            return "C"
        if pct >= 35:
            return "D"
        return "F"


class SyllabusItemSerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)

    class Meta:
        model = SyllabusItem
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)


class AcademicTargetSerializer(serializers.ModelSerializer):
    section_label = serializers.SerializerMethodField()
    subject_name = serializers.CharField(source="subject.name", read_only=True)

    class Meta:
        model = AcademicTarget
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.section)


class ImportJobSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ImportJob
        fields = "__all__"
        read_only_fields = [
            "id", "school", "headers", "preview_summary", "error_rows", "status",
            "total_rows", "created_count", "updated_count", "skipped_count",
            "error_count", "uploaded_by", "created_at", "updated_at",
        ]

    def get_uploaded_by_name(self, obj):
        return obj.uploaded_by.get_full_name() if obj.uploaded_by else ""
