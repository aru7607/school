from django.conf import settings
from django.db import models

from apps.core.models import TenantModel


def default_visible_roles():
    return ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT"]


class KnowledgeDocument(TenantModel):
    class Category(models.TextChoices):
        POLICY = "POLICY", "School Policy"
        CALENDAR = "CALENDAR", "Academic Calendar"
        SYLLABUS = "SYLLABUS", "Syllabus"
        FEES = "FEES", "Fee Policy"
        TRANSPORT = "TRANSPORT", "Transport Rules"
        FAQ = "FAQ", "General FAQ"

    title = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.POLICY)
    content = models.TextField()
    file = models.FileField(upload_to="ai_kb/docs/", blank=True, null=True)
    is_approved = models.BooleanField(default=True)
    visible_to_roles = models.JSONField(default=default_visible_roles)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class KnowledgeChunk(TenantModel):
    document = models.ForeignKey(KnowledgeDocument, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField(default=0)
    text = models.TextField()

    class Meta:
        ordering = ["document", "chunk_index"]


class AIUsageLog(TenantModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_logs")
    query = models.TextField()
    answer = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=32, default="extractive")
    is_fallback = models.BooleanField(default=True)
    answered_from_data = models.BooleanField(default=True)
    latency_ms = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]


class AIApprovalRequest(TenantModel):
    """Human-in-the-loop approval queue for sensitive operations requested through AI."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Human Approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    action_summary = models.CharField(max_length=255)
    raw_query = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="ai_approvals"
    )
    review_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
