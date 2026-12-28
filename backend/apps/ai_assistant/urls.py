from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AIApprovalRequestViewSet, AIAskView, AIUsageLogViewSet, KnowledgeDocumentViewSet

router = DefaultRouter()
router.register("documents", KnowledgeDocumentViewSet, basename="ai-document")
router.register("usage-logs", AIUsageLogViewSet, basename="ai-usage-log")
router.register("approvals", AIApprovalRequestViewSet, basename="ai-approval")

urlpatterns = [
    path("ask/", AIAskView.as_view(), name="ai-ask"),
    path("", include(router.urls)),
]
