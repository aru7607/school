from django.conf import settings
from django.db import models

from apps.academics.models import Section
from apps.core.models import TenantModel


class Notice(TenantModel):
    class Audience(models.TextChoices):
        SCHOOL = "SCHOOL", "School-Wide"
        CLASS = "CLASS", "Class-Wise"
        PARENTS = "PARENTS", "Parents Only"
        STUDENTS = "STUDENTS", "Students Only"
        STAFF = "STAFF", "Staff Only"
        EMERGENCY = "EMERGENCY", "Emergency Alert"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        NORMAL = "NORMAL", "Normal"
        HIGH = "HIGH", "High"
        URGENT = "URGENT", "Urgent"

    title = models.CharField(max_length=200)
    content = models.TextField()
    audience = models.CharField(max_length=16, choices=Audience.choices, default=Audience.SCHOOL)
    target_section = models.ForeignKey(
        Section, on_delete=models.CASCADE, null=True, blank=True, related_name="notices"
    )
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.NORMAL)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_notices"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_notices"
    )
    is_approved = models.BooleanField(default=True)
    is_published = models.BooleanField(default=True)
    attachment = models.FileField(upload_to="notices/attachments/", blank=True, null=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Notification(TenantModel):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications", db_index=True
    )
    title = models.CharField(max_length=180)
    message = models.TextField()
    category = models.CharField(max_length=32, default="GENERAL")
    is_read = models.BooleanField(default=False, db_index=True)
    link_url = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read", "created_at"])]


class SchoolEvent(TenantModel):
    title = models.CharField(max_length=180)
    category = models.CharField(max_length=50, default="General")
    description = models.TextField(blank=True)
    start_date = models.DateTimeField(db_index=True)
    end_date = models.DateTimeField(null=True, blank=True)
    location = models.CharField(max_length=160, blank=True)
    is_public = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["start_date"]


class Complaint(TenantModel):
    class Category(models.TextChoices):
        ACADEMIC = "ACADEMIC", "Academic"
        TRANSPORT = "TRANSPORT", "Transport"
        FEES = "FEES", "Fees & Billing"
        FACILITY = "FACILITY", "Facility & Infrastructure"
        BEHAVIOR = "BEHAVIOR", "Conduct & Bullying"
        OTHER = "OTHER", "Other"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        URGENT = "URGENT", "Urgent"

    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Submitted"
        UNDER_REVIEW = "UNDER_REVIEW", "Under Review"
        ASSIGNED = "ASSIGNED", "Assigned"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    description = models.TextField()
    attachment = models.FileField(upload_to="complaints/attachments/", blank=True, null=True)
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="submitted_complaints"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_complaints"
    )
    is_private = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class ComplaintComment(TenantModel):
    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField()
    is_internal = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]


class ComplaintStatusHistory(TenantModel):
    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="status_history")
    old_status = models.CharField(max_length=16, blank=True)
    new_status = models.CharField(max_length=16)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Poll(TenantModel):
    class Scope(models.TextChoices):
        SCHOOL = "SCHOOL", "School-Wide"
        CLASS = "CLASS", "Assigned Class"

    question = models.CharField(max_length=240)
    description = models.TextField(blank=True)
    scope = models.CharField(max_length=10, choices=Scope.choices, default=Scope.SCHOOL)
    target_section = models.ForeignKey(
        Section, on_delete=models.CASCADE, null=True, blank=True, related_name="polls"
    )
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class PollOption(TenantModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=160)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class PollVote(TenantModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes")
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="votes")
    voter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="poll_votes")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["poll", "voter"], name="uniq_poll_voter")
        ]


class CommunityChannel(TenantModel):
    """Class-specific moderated discussion channel (no public access)."""

    section = models.OneToOneField(Section, on_delete=models.CASCADE, related_name="community_channel")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_locked = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class CommunityMessage(TenantModel):
    channel = models.ForeignKey(CommunityChannel, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="community_messages")
    body = models.TextField(max_length=1500)
    is_deleted = models.BooleanField(default=False)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="moderated_messages"
    )
    deletion_reason = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["created_at"]


class MessageReport(TenantModel):
    message = models.ForeignKey(CommunityMessage, on_delete=models.CASCADE, related_name="reports")
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reason = models.CharField(max_length=255)
    status = models.CharField(
        max_length=16,
        choices=[("OPEN", "Open"), ("REVIEWED", "Reviewed"), ("ACTIONED", "Actioned")],
        default="OPEN",
    )

    class Meta:
        ordering = ["-created_at"]
