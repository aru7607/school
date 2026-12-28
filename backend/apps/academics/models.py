from django.conf import settings
from django.db import models

from apps.accounts.models import ParentProfile, TeacherProfile
from apps.core.models import TenantModel


class AcademicYear(TenantModel):
    name = models.CharField(max_length=32)  # e.g., "2026-2027"
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="uniq_school_academic_year")
        ]
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.school.code} {self.name}"


class ClassLevel(TenantModel):
    name = models.CharField(max_length=50)  # e.g., "Grade 1" .. "Grade 12"
    order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="uniq_school_class_name")
        ]
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Section(TenantModel):
    class_level = models.ForeignKey(ClassLevel, on_delete=models.CASCADE, related_name="sections")
    name = models.CharField(max_length=20)  # A, B, C
    room_number = models.CharField(max_length=30, blank=True)
    capacity = models.PositiveSmallIntegerField(default=35)
    class_teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="homeroom_sections"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "class_level", "name"], name="uniq_section_per_class")
        ]
        ordering = ["class_level__order", "name"]

    def __str__(self):
        return f"{self.class_level.name} - {self.name}"


class Subject(TenantModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=24)
    department = models.CharField(max_length=80, blank=True)
    is_elective = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "code"], name="uniq_school_subject_code")
        ]
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class ClassSubject(TenantModel):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="class_subjects")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="class_assignments")
    teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="class_subjects"
    )
    periods_per_week = models.PositiveSmallIntegerField(default=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["section", "subject"], name="uniq_section_subject")
        ]

    def __str__(self):
        return f"{self.section} - {self.subject.code}"


class Student(TenantModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        TRANSFERRED = "TRANSFERRED", "Transferred"
        GRADUATED = "GRADUATED", "Graduated"
        INACTIVE = "INACTIVE", "Inactive"

    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"
        OTHER = "OTHER", "Other"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_record",
    )
    student_code = models.CharField(max_length=32, db_index=True)
    full_name = models.CharField(max_length=160, db_index=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=Gender.choices, default=Gender.OTHER)
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="students")
    roll_number = models.PositiveIntegerField(null=True, blank=True)
    parent_name = models.CharField(max_length=160, blank=True)
    parent_phone = models.CharField(max_length=32, blank=True)
    parent_email = models.EmailField(blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=32, blank=True)
    admission_date = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    emergency_contact = models.CharField(max_length=160, blank=True)
    blood_group = models.CharField(max_length=8, blank=True)
    transport_notes = models.CharField(max_length=200, blank=True)
    photo = models.ImageField(upload_to="students/photos/", blank=True, null=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "student_code"], name="uniq_school_student_code"),
        ]
        indexes = [
            models.Index(fields=["school", "section", "status"]),
            models.Index(fields=["school", "full_name"]),
        ]
        ordering = ["section__class_level__order", "section__name", "roll_number", "full_name"]

    def __str__(self):
        return f"{self.student_code} - {self.full_name}"


class ParentStudentLink(TenantModel):
    parent = models.ForeignKey(ParentProfile, on_delete=models.CASCADE, related_name="student_links")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="parent_links")
    relationship = models.CharField(max_length=40, default="Parent")
    is_primary = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["parent", "student"], name="uniq_parent_student_link")
        ]


class StudentClassHistory(TenantModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="class_history")
    from_section = models.ForeignKey(
        Section, on_delete=models.SET_NULL, null=True, blank=True, related_name="transfer_outs"
    )
    to_section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name="transfer_ins")
    effective_date = models.DateField()
    reason = models.CharField(max_length=255, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["-effective_date", "-created_at"]


class TimetableEntry(TenantModel):
    class Day(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="timetable_entries")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="timetable_entries")
    teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="timetable_entries"
    )
    day_of_week = models.IntegerField(choices=Day.choices)
    period_number = models.PositiveSmallIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=32, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["section", "day_of_week", "period_number"], name="uniq_section_timetable_slot"
            )
        ]
        ordering = ["day_of_week", "period_number"]


class Homework(TenantModel):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="homeworks")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="homeworks")
    teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="homeworks"
    )
    title = models.CharField(max_length=180)
    description = models.TextField()
    due_date = models.DateField(db_index=True)
    kind = models.CharField(
        max_length=16,
        choices=[("HOMEWORK", "Homework"), ("ASSIGNMENT", "Assignment")],
        default="HOMEWORK",
    )
    max_points = models.PositiveSmallIntegerField(default=20)
    attachment = models.FileField(upload_to="homework/attachments/", blank=True, null=True)

    class Meta:
        ordering = ["-due_date", "-created_at"]


class HomeworkSubmission(TenantModel):
    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="homework_submissions")
    text_response = models.TextField(blank=True)
    attachment = models.FileField(upload_to="homework/submissions/", blank=True, null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    grade = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["homework", "student"], name="uniq_hw_student_submission")
        ]


class Examination(TenantModel):
    name = models.CharField(max_length=120)
    term = models.CharField(max_length=60, default="Term 1")
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.SET_NULL, null=True, blank=True, related_name="examinations"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    is_published = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self):
        return f"{self.name} ({self.term})"


class ExamSubject(TenantModel):
    examination = models.ForeignKey(Examination, on_delete=models.CASCADE, related_name="exam_subjects")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="exam_subjects")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="exam_subjects")
    exam_date = models.DateField(null=True, blank=True)
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=100)
    pass_marks = models.DecimalField(max_digits=6, decimal_places=2, default=35)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["examination", "section", "subject"], name="uniq_exam_section_subject"
            )
        ]


class Mark(TenantModel):
    exam_subject = models.ForeignKey(ExamSubject, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="marks")
    marks_obtained = models.DecimalField(max_digits=6, decimal_places=2)
    is_absent = models.BooleanField(default=False)
    remarks = models.CharField(max_length=160, blank=True)
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["exam_subject", "student"], name="uniq_exam_student_mark")
        ]


class SyllabusItem(TenantModel):
    class Status(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Not Started"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="syllabus_items")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="syllabus_items")
    unit_title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    target_date = models.DateField(null=True, blank=True)
    completion_percent = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NOT_STARTED)

    class Meta:
        ordering = ["target_date", "unit_title"]


class AcademicTarget(TenantModel):
    class Horizon(models.TextChoices):
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"

    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="academic_targets")
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=180)
    horizon = models.CharField(max_length=16, choices=Horizon.choices, default=Horizon.WEEKLY)
    period_start = models.DateField()
    period_end = models.DateField()
    target_metric = models.CharField(max_length=120, blank=True)
    progress_percent = models.PositiveSmallIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-period_start"]


class ImportJob(TenantModel):
    class Status(models.TextChoices):
        UPLOADED = "UPLOADED", "Uploaded / Pending Preview"
        PREVIEWED = "PREVIEWED", "Validated Preview Ready"
        COMPLETED = "COMPLETED", "Import Completed"
        FAILED = "FAILED", "Failed"

    entity_type = models.CharField(max_length=32, default="STUDENTS")
    original_filename = models.CharField(max_length=255)
    uploaded_file = models.FileField(upload_to="imports/originals/")
    column_mapping = models.JSONField(default=dict, blank=True)
    headers = models.JSONField(default=list, blank=True)
    preview_summary = models.JSONField(default=dict, blank=True)
    error_rows = models.JSONField(default=list, blank=True)
    overwrite_existing = models.BooleanField(default=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.UPLOADED)
    total_rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
