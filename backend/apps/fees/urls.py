from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import FeeDiscountViewSet, FeeStructureViewSet, PaymentViewSet, StudentFeeViewSet

router = DefaultRouter()
router.register("structures", FeeStructureViewSet, basename="fee-structure")
router.register("discounts", FeeDiscountViewSet, basename="fee-discount")
router.register("student-fees", StudentFeeViewSet, basename="student-fee")
router.register("payments", PaymentViewSet, basename="payment")

urlpatterns = [path("", include(router.urls))]
