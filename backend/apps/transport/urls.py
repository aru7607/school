from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    BusTripViewSet,
    BusViewSet,
    DriverViewSet,
    EmergencyAlertViewSet,
    RouteStopViewSet,
    RouteViewSet,
    SchoolTripViewSet,
    StudentTransportViewSet,
)

router = DefaultRouter()
router.register("drivers", DriverViewSet, basename="driver")
router.register("buses", BusViewSet, basename="bus")
router.register("routes", RouteViewSet, basename="route")
router.register("stops", RouteStopViewSet, basename="route-stop")
router.register("assignments", StudentTransportViewSet, basename="transport-assignment")
router.register("bus-trips", BusTripViewSet, basename="bus-trip")
router.register("emergencies", EmergencyAlertViewSet, basename="emergency-alert")
router.register("school-trips", SchoolTripViewSet, basename="school-trip")

urlpatterns = [path("", include(router.urls))]
