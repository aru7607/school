from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CommunityChannelViewSet,
    CommunityMessageViewSet,
    ComplaintViewSet,
    MessageReportViewSet,
    NoticeViewSet,
    NotificationViewSet,
    PollViewSet,
    SchoolEventViewSet,
)

router = DefaultRouter()
router.register("notices", NoticeViewSet, basename="notice")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("events", SchoolEventViewSet, basename="event")
router.register("complaints", ComplaintViewSet, basename="complaint")
router.register("polls", PollViewSet, basename="poll")
router.register("community-channels", CommunityChannelViewSet, basename="community-channel")
router.register("community-messages", CommunityMessageViewSet, basename="community-message")
router.register("message-reports", MessageReportViewSet, basename="message-report")

urlpatterns = [path("", include(router.urls))]
