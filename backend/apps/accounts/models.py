import secrets
from datetime import timedelta
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.models import School, TenantModel, TimeStampedUUIDModel


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.SUPER_ADMIN)
        return self.create_user(email, password, **extra_fields)


def default_notification_prefs():
    return {"email": True, "sms": True, "whatsapp": False, "in_app": True}


class User(AbstractBaseUser, PermissionsMixin, TimeStampedUUIDModel):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
        PRINCIPAL = "PRINCIPAL", "School Principal"
        ADMIN = "ADMIN", "School Administrator"
        ACCOUNTANT = "ACCOUNTANT", "Accountant"
        TEACHER = "TEACHER", "Teacher"
        PARENT = "PARENT", "Parent"
        STUDENT = "STUDENT", "Student"
        DRIVER = "DRIVER", "Transport Driver"

    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STUDENT, db_index=True)
    school = models.ForeignKey(
        School, on_delete=models.CASCADE, null=True, blank=True, related_name="users", db_index=True
    )
    avatar = models.ImageField(upload_to="users/avatars/", blank=True, null=True)
    bio = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=True)
    must_change_password = models.BooleanField(default=False)
    notification_prefs = models.JSONField(default=default_notification_prefs)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name"]

    class Meta:
        ordering = ["first_name", "last_name", "email"]
        indexes = [
            models.Index(fields=["school", "role"]),
        ]

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email

    def __str__(self):
        return f"{self.get_full_name()} ({self.role})"


class PasswordResetToken(TimeStampedUUIDModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reset_tokens")
    token = models.CharField(max_length=96, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def issue_for(cls, user, ttl_minutes=60):
        return cls.objects.create(
            user=user,
            token=secrets.token_urlsafe(32),
            expires_at=timezone.now() + timedelta(minutes=ttl_minutes),
        )

    def is_valid(self):
        return self.used_at is None and self.expires_at > timezone.now()


class TeacherProfile(TenantModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="teacher_profile")
    employee_code = models.CharField(max_length=32)
    department = models.CharField(max_length=80, blank=True)
    qualification = models.CharField(max_length=120, blank=True)
    specialization = models.CharField(max_length=120, blank=True)
    joining_date = models.DateField(null=True, blank=True)
    emergency_contact = models.CharField(max_length=60, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "employee_code"], name="uniq_teacher_emp_code")
        ]
        ordering = ["employee_code"]

    def __str__(self):
        return f"{self.employee_code} - {self.user.get_full_name()}"


class StaffProfile(TenantModel):
    class Category(models.TextChoices):
        ADMIN = "ADMIN", "Administration"
        ACCOUNTING = "ACCOUNTING", "Accounts & Finance"
        LIBRARY = "LIBRARY", "Library"
        LAB = "LAB", "Laboratory"
        SUPPORT = "SUPPORT", "Support Staff"
        SECURITY = "SECURITY", "Security"
        TRANSPORT = "TRANSPORT", "Transport"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    employee_code = models.CharField(max_length=32)
    designation = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.ADMIN)
    joining_date = models.DateField(null=True, blank=True)
    emergency_contact = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "employee_code"], name="uniq_staff_emp_code")
        ]
        ordering = ["employee_code"]

    def __str__(self):
        return f"{self.employee_code} - {self.user.get_full_name()}"


class ParentProfile(TenantModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="parent_profile")
    occupation = models.CharField(max_length=100, blank=True)
    relation_default = models.CharField(max_length=40, default="Parent")
    alternate_phone = models.CharField(max_length=32, blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return f"Parent: {self.user.get_full_name()}"
