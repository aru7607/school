from django.conf import settings
from django.db import models

from apps.academics.models import Section, Student
from apps.core.models import TenantModel


class AttendanceRecord(TenantModel):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        LATE = "LATE", "Late"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance_records")
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="attendance_records")
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PRESENT)
    remarks = models.CharField(max_length=200, blank=True)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance_marked"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance_updated"
    )
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "section", "date"], name="uniq_student_section_date_attendance"
            )
        ]
        indexes = [
            models.Index(fields=["school", "date", "section"]),
            models.Index(fields=["school", "student", "date"]),
        ]
        ordering = ["-date", "student__roll_number", "student__full_name"]

    def __str__(self):
        return f"{self.student.student_code} {self.date}: {self.status}"


class AttendanceCorrectionRequest(TenantModel):
    class ReviewStatus(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    record = models.ForeignKey(
        AttendanceRecord, on_delete=models.CASCADE, related_name="correction_requests"
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_correction_requests"
    )
    current_status = models.CharField(max_length=10, choices=AttendanceRecord.Status.choices)
    requested_status = models.CharField(max_length=10, choices=AttendanceRecord.Status.choices)
    reason = models.TextField()
    review_status = models.CharField(
        max_length=16, choices=ReviewStatus.choices, default=ReviewStatus.PENDING
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_corrections"
    )
    review_note = models.CharField(max_length=255, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
