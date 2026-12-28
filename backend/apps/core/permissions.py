import os
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from rest_framework import permissions, viewsets
from rest_framework.exceptions import PermissionDenied

from .models import AuditLog

SUPER_ADMIN = "SUPER_ADMIN"
PRINCIPAL = "PRINCIPAL"
ADMIN = "ADMIN"
ACCOUNTANT = "ACCOUNTANT"
TEACHER = "TEACHER"
PARENT = "PARENT"
STUDENT = "STUDENT"
DRIVER = "DRIVER"

MANAGEMENT_ROLES = {PRINCIPAL, ADMIN}
ALL_STAFF_ROLES = {PRINCIPAL, ADMIN, ACCOUNTANT, TEACHER, DRIVER}


def get_client_ip(request):
    if request is None:
        return None
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit(request, action: str, resource_type: str, resource_id="", summary="", metadata=None, school=None):
    user = getattr(request, "user", None)
    if user and not user.is_authenticated:
        user = None
    target_school = school or (getattr(user, "school", None) if user else None)
    AuditLog.objects.create(
        school=target_school,
        actor=user,
        actor_email=getattr(user, "email", "") if user else "",
        actor_role=getattr(user, "role", "") if user else "",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id or ""),
        summary=summary[:255],
        metadata=metadata or {},
        ip_address=get_client_ip(request),
    )


def validate_upload_file(uploaded_file):
    if not uploaded_file:
        return uploaded_file
    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise ValidationError(f"Unsupported file type '{ext}'. Allowed: {sorted(settings.ALLOWED_UPLOAD_EXTENSIONS)}")
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise ValidationError(f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.")
    return uploaded_file


class IsSuperAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == SUPER_ADMIN)


class HasRole(permissions.BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        roles = getattr(view, "allowed_roles", self.allowed_roles)
        if not roles:
            return True
        return request.user.role in roles


class IsSchoolMember(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.role == SUPER_ADMIN:
            return True
        return user.school_id is not None

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.role == SUPER_ADMIN:
            return True
        if hasattr(obj, "school_id"):
            return obj.school_id == user.school_id
        return True


def role_permission(*roles):
    class _RolePerm(permissions.BasePermission):
        def has_permission(self, request, view):
            return bool(
                request.user
                and request.user.is_authenticated
                and request.user.role in roles
            )

    return _RolePerm


class TenantViewSetMixin:
    """Enforces strict school_id tenant scoping across list/retrieve/create/update/delete."""

    permission_classes = [IsSchoolMember]

    def get_school(self):
        user = self.request.user
        if user.role == SUPER_ADMIN:
            school_id = self.request.query_params.get("school_id") or self.request.data.get("school")
            if school_id:
                from .models import School
                return School.objects.filter(id=school_id).first()
            return user.school
        if not user.school_id:
            raise PermissionDenied("User is not assigned to any school.")
        return user.school

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user.is_authenticated:
            return qs.none()
        if user.role == SUPER_ADMIN:
            school_id = self.request.query_params.get("school_id")
            if school_id and hasattr(qs.model, "school_id"):
                return qs.filter(school_id=school_id)
            return qs
        if hasattr(qs.model, "school_id"):
            return qs.filter(school_id=user.school_id)
        return qs

    def perform_create(self, serializer):
        school = self.get_school()
        if school is None and hasattr(serializer.Meta.model, "school_id"):
            raise PermissionDenied("A school tenant context is required.")
        if hasattr(serializer.Meta.model, "school_id"):
            obj = serializer.save(school=school)
        else:
            obj = serializer.save()
        record_audit(
            self.request,
            "CREATE",
            obj.__class__.__name__,
            obj.pk,
            f"Created {obj.__class__.__name__} ({obj})",
            school=getattr(obj, "school", school),
        )
        return obj

    def perform_update(self, serializer):
        obj = serializer.save()
        record_audit(
            self.request,
            "UPDATE",
            obj.__class__.__name__,
            obj.pk,
            f"Updated {obj.__class__.__name__} ({obj})",
            school=getattr(obj, "school", None),
        )
        return obj

    def perform_destroy(self, instance):
        obj_id = instance.pk
        obj_name = instance.__class__.__name__
        school = getattr(instance, "school", None)
        summary = f"Deleted {obj_name} ({instance})"
        instance.delete()
        record_audit(self.request, "DELETE", obj_name, obj_id, summary, school=school)


class TenantModelViewSet(TenantViewSetMixin, viewsets.ModelViewSet):
    pass
