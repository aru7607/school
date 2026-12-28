from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AttendanceCorrectionViewSet, AttendanceRecordViewSet

router = DefaultRouter()
router.register("records", AttendanceRecordViewSet, basename="attendance-record")
router.register("corrections", AttendanceCorrectionViewSet, basename="attendance-correction")

urlpatterns = [path("", include(router.urls))]
