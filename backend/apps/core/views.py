from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .adapters import get_integration_status_snapshot
from .models import (
    AuditLog,
    IntegrationConfig,
    NotificationDeliveryLog,
    PlatformConfig,
    PrivacyRequest,
    School,
    SubscriptionPlan,
)
from .permissions import (
    ADMIN,
    IsSchoolMember,
    IsSuperAdmin,
    PRINCIPAL,
    SUPER_ADMIN,
    TenantModelViewSet,
    record_audit,
)
from .serializers import (
    AuditLogSerializer,
    IntegrationConfigSerializer,
    NotificationDeliveryLogSerializer,
    PlatformConfigSerializer,
    PrivacyRequestSerializer,
    SchoolSerializer,
    SubscriptionPlanSerializer,
)


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = []

    def get(self, request):
        db_ok = True
        db_engine = settings.DATABASES["default"]["ENGINE"].split(".")[-1]
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            db_ok = False
        return Response(
            {
                "status": "healthy" if db_ok else "degraded",
                "database": {"ok": db_ok, "engine": db_engine},
                "demo_mode": settings.DEMO_MODE,
                "timestamp": timezone.now().isoformat(),
                "integrations": get_integration_status_snapshot(),
            },
            status=status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class SubscriptionPlanViewSet(viewsets.ModelViewSet):
    queryset = SubscriptionPlan.objects.all()
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsSuperAdmin]
    search_fields = ["name", "code"]


class SchoolViewSet(viewsets.ModelViewSet):
    queryset = School.objects.select_related("subscription_plan").all()
    serializer_class = SchoolSerializer
    search_fields = ["name", "slug", "code", "city"]
    filterset_fields = ["status", "is_demo", "subscription_plan"]

    def get_permissions(self):
        if self.action in ("create", "destroy"):
            return [IsSuperAdmin()]
        return [IsSchoolMember()]

    def get_queryset(self):
        user = self.request.user
        if user.role == SUPER_ADMIN:
            return super().get_queryset()
        return super().get_queryset().filter(pk=user.school_id)

    def perform_update(self, serializer):
        user = self.request.user
        if user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only Principal, Admin, or Super Admin can update school settings.")
        school = serializer.save()
        record_audit(self.request, "UPDATE", "School", school.pk, f"Updated school {school.name}", school=school)

    @action(detail=False, methods=["get", "patch"], url_path="my-school")
    def my_school(self, request):
        if not request.user.school:
            return Response({"detail": "No school assigned to this account."}, status=404)
        school = request.user.school
        if request.method == "PATCH":
            if request.user.role not in (PRINCIPAL, ADMIN, SUPER_ADMIN):
                return Response({"detail": "Permission denied."}, status=403)
            ser = self.get_serializer(school, data=request.data, partial=True)
            ser.is_valid(raise_exception=True)
            ser.save()
            record_audit(request, "UPDATE", "School", school.pk, "Updated school settings", school=school)
            return Response(ser.data)
        return Response(self.get_serializer(school).data)


class PlatformConfigViewSet(viewsets.ModelViewSet):
    queryset = PlatformConfig.objects.all()
    serializer_class = PlatformConfigSerializer
    permission_classes = [IsSuperAdmin]


class IntegrationConfigViewSet(TenantModelViewSet):
    queryset = IntegrationConfig.objects.all()
    serializer_class = IntegrationConfigSerializer
    filterset_fields = ["provider_type", "is_enabled", "is_mock_mode"]

    def get_queryset(self):
        user = self.request.user
        if user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return IntegrationConfig.objects.none()
        return super().get_queryset()

    @action(detail=False, methods=["get"], url_path="status")
    def status_snapshot(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return Response({"detail": "Forbidden"}, status=403)
        return Response(get_integration_status_snapshot())


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related("actor", "school").all()
    serializer_class = AuditLogSerializer
    filterset_fields = ["action", "resource_type", "actor_role"]
    search_fields = ["actor_email", "summary", "resource_type", "resource_id"]

    def get_queryset(self):
        user = self.request.user
        if user.role == SUPER_ADMIN:
            school_id = self.request.query_params.get("school_id")
            return self.queryset.filter(school_id=school_id) if school_id else self.queryset
        if user.role in (PRINCIPAL, ADMIN):
            return self.queryset.filter(school_id=user.school_id)
        return self.queryset.none()


class PrivacyRequestViewSet(TenantModelViewSet):
    queryset = PrivacyRequest.objects.select_related("requester", "reviewed_by").all()
    serializer_class = PrivacyRequestSerializer
    filterset_fields = ["request_type", "status"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        return qs.filter(requester=self.request.user)

    def perform_create(self, serializer):
        obj = serializer.save(school=self.get_school(), requester=self.request.user)
        record_audit(
            self.request,
            "PRIVACY_REQUEST",
            "PrivacyRequest",
            obj.pk,
            f"Submitted {obj.request_type} request",
            school=obj.school,
        )

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return Response({"detail": "Only management may review privacy requests."}, status=403)
        obj = self.get_object()
        new_status = request.data.get("status")
        if new_status not in ("APPROVED", "COMPLETED", "REJECTED"):
            return Response({"detail": "Invalid status."}, status=400)
        obj.status = new_status
        obj.resolution_note = request.data.get("resolution_note", "")
        obj.reviewed_by = request.user
        obj.resolved_at = timezone.now()
        obj.save()
        record_audit(request, "PRIVACY_REVIEW", "PrivacyRequest", obj.pk, f"Marked {new_status}", school=obj.school)
        return Response(self.get_serializer(obj).data)


class NotificationDeliveryLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = NotificationDeliveryLog.objects.all()
    serializer_class = NotificationDeliveryLogSerializer
    filterset_fields = ["channel", "is_mock", "status"]

    def get_queryset(self):
        user = self.request.user
        if user.role == SUPER_ADMIN:
            return self.queryset
        if user.role in (PRINCIPAL, ADMIN):
            return self.queryset.filter(school_id=user.school_id)
        return self.queryset.none()


class SchoolBackupExportView(APIView):
    """Export a tenant-scoped JSON snapshot backup for Principal/Admin."""

    def get(self, request):
        if request.user.role not in (PRINCIPAL, ADMIN, SUPER_ADMIN):
            return Response({"detail": "Forbidden"}, status=403)
        school = request.user.school
        if not school:
            return Response({"detail": "No school context"}, status=400)

        from apps.academics.models import ClassLevel, Section, Student, Subject
        from apps.comms.models import Notice
        from apps.fees.models import FeeStructure, Payment, StudentFee
        from apps.transport.models import Bus, Route

        payload = {
            "exported_at": timezone.now().isoformat(),
            "school": {"id": str(school.id), "name": school.name, "code": school.code},
            "is_demo": school.is_demo,
            "counts": {
                "classes": ClassLevel.objects.filter(school=school).count(),
                "sections": Section.objects.filter(school=school).count(),
                "students": Student.objects.filter(school=school).count(),
                "subjects": Subject.objects.filter(school=school).count(),
                "buses": Bus.objects.filter(school=school).count(),
            },
            "classes": list(ClassLevel.objects.filter(school=school).values("name", "order")),
            "sections": list(Section.objects.filter(school=school).values("name", "class_level__name")),
            "students": list(
                Student.objects.filter(school=school).values(
                    "student_code", "full_name", "status", "roll_number", "section__name", "section__class_level__name"
                )
            ),
            "fee_structures": list(FeeStructure.objects.filter(school=school).values("name", "amount", "frequency")),
            "payments": list(
                Payment.objects.filter(school=school).values(
                    "receipt_number", "amount", "status", "mode", "gateway_mode", "paid_at"
                )
            ),
            "notices": list(Notice.objects.filter(school=school).values("title", "audience", "priority", "is_published")),
            "routes": list(Route.objects.filter(school=school).values("name", "code")),
        }
        record_audit(request, "BACKUP_EXPORT", "School", school.pk, "Exported school JSON backup", school=school)
        resp = JsonResponse(payload, json_dumps_params={"indent": 2, "default": str})
        resp["Content-Disposition"] = f'attachment; filename="schoolos-backup-{school.slug}.json"'
        return resp
