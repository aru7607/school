from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AuditLogViewSet,
    HealthCheckView,
    IntegrationConfigViewSet,
    NotificationDeliveryLogViewSet,
    PlatformConfigViewSet,
    PrivacyRequestViewSet,
    SchoolBackupExportView,
    SchoolViewSet,
    SubscriptionPlanViewSet,
)

router = DefaultRouter()
router.register("plans", SubscriptionPlanViewSet, basename="plan")
router.register("schools", SchoolViewSet, basename="school")
router.register("platform-config", PlatformConfigViewSet, basename="platform-config")
router.register("integrations", IntegrationConfigViewSet, basename="integration")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
router.register("privacy-requests", PrivacyRequestViewSet, basename="privacy-request")
router.register("delivery-logs", NotificationDeliveryLogViewSet, basename="delivery-log")

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("backup-export/", SchoolBackupExportView.as_view(), name="backup-export"),
    path("", include(router.urls)),
]
