import uuid
from django.conf import settings
from django.db import models


class TimeStampedUUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SubscriptionPlan(TimeStampedUUIDModel):
    name = models.CharField(max_length=80, unique=True)
    code = models.SlugField(max_length=40, unique=True)
    max_students = models.PositiveIntegerField(default=500)
    max_staff = models.PositiveIntegerField(default=60)
    max_buses = models.PositiveIntegerField(default=10)
    monthly_price_usd = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    features = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["monthly_price_usd"]

    def __str__(self):
        return self.name


class School(TimeStampedUUIDModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        TRIAL = "TRIAL", "Trial"
        SUSPENDED = "SUSPENDED", "Suspended"

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=80, unique=True, db_index=True)
    code = models.CharField(max_length=24, unique=True)
    email = models.EmailField()
    phone = models.CharField(max_length=32, blank=True)
    website = models.URLField(blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, default="India")
    logo = models.ImageField(upload_to="schools/logos/", blank=True, null=True)
    brand_primary = models.CharField(max_length=16, default="#0F2544")
    brand_accent = models.CharField(max_length=16, default="#2563EB")
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    currency = models.CharField(max_length=8, default="INR")
    academic_year_label = models.CharField(max_length=32, default="2026-2027")
    subscription_plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.SET_NULL, null=True, blank=True, related_name="schools"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    is_demo = models.BooleanField(default=False)
    settings_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class TenantModel(TimeStampedUUIDModel):
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )

    class Meta:
        abstract = True


class PlatformConfig(TimeStampedUUIDModel):
    key = models.CharField(max_length=100, unique=True)
    value = models.JSONField(default=dict)
    description = models.CharField(max_length=255, blank=True)
    is_public = models.BooleanField(default=False)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return self.key


class IntegrationConfig(TenantModel):
    class ProviderType(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"
        WHATSAPP = "WHATSAPP", "WhatsApp"
        PAYMENT = "PAYMENT", "Payment Gateway"
        AI_LLM = "AI_LLM", "AI LLM Provider"
        STORAGE = "STORAGE", "Object Storage"
        MAPS = "MAPS", "Maps & Geocoding"

    provider_type = models.CharField(max_length=20, choices=ProviderType.choices)
    provider_name = models.CharField(max_length=60, default="mock")
    is_enabled = models.BooleanField(default=False)
    is_mock_mode = models.BooleanField(default=True)
    public_config = models.JSONField(default=dict, blank=True)
    status_note = models.CharField(max_length=255, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["school", "provider_type"], name="uniq_school_integration_type"
            )
        ]

    def __str__(self):
        return f"{self.school.code}:{self.provider_type}:{self.provider_name}"


class AuditLog(TimeStampedUUIDModel):
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, null=True, blank=True, related_name="audit_logs", db_index=True
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_actions"
    )
    actor_email = models.CharField(max_length=150, blank=True)
    actor_role = models.CharField(max_length=32, blank=True)
    action = models.CharField(max_length=80, db_index=True)
    resource_type = models.CharField(max_length=80, db_index=True)
    resource_id = models.CharField(max_length=80, blank=True)
    summary = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["school", "created_at"]),
            models.Index(fields=["resource_type", "resource_id"]),
        ]

    def __str__(self):
        return f"[{self.action}] {self.resource_type}:{self.resource_id}"


class PrivacyRequest(TenantModel):
    class RequestType(models.TextChoices):
        DATA_EXPORT = "DATA_EXPORT", "Data Export"
        DATA_DELETION = "DATA_DELETION", "Data Deletion"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        APPROVED = "APPROVED", "Approved"
        COMPLETED = "COMPLETED", "Completed"
        REJECTED = "REJECTED", "Rejected"

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="privacy_requests"
    )
    request_type = models.CharField(max_length=20, choices=RequestType.choices)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_privacy_requests"
    )
    resolution_note = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class NotificationDeliveryLog(TenantModel):
    class Channel(models.TextChoices):
        IN_APP = "IN_APP", "In-App"
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"
        WHATSAPP = "WHATSAPP", "WhatsApp"

    channel = models.CharField(max_length=16, choices=Channel.choices)
    recipient = models.CharField(max_length=160)
    subject = models.CharField(max_length=200, blank=True)
    body_preview = models.TextField(blank=True)
    provider = models.CharField(max_length=40, default="mock")
    is_mock = models.BooleanField(default=True)
    status = models.CharField(max_length=32, default="MOCK_RECORDED")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
