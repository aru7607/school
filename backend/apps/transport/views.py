import math
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.academics.models import Student
from apps.academics.views import get_accessible_student_ids, get_parent_student_ids
from apps.comms.models import Notification
from apps.core.permissions import (
    ADMIN,
    DRIVER,
    PARENT,
    PRINCIPAL,
    STUDENT,
    SUPER_ADMIN,
    TEACHER,
    TenantModelViewSet,
    record_audit,
)

from .models import (
    Bus,
    BusTrip,
    DriverProfile,
    EmergencyAlert,
    GPSLocation,
    Route,
    RouteStop,
    SchoolTrip,
    StudentTransportAssignment,
    TripAttendance,
    TripParticipant,
)

STALE_AFTER_SECONDS = 120


def _haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _broadcast_bus(school_id, bus_id, payload):
    try:
        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(
                f"school_{school_id}_bus_{bus_id}",
                {"type": "gps_update", "payload": payload},
            )
    except Exception:
        pass


class DriverProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    email = serializers.CharField(source="user.email", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = DriverProfile
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_full_name(self, obj):
        return obj.user.get_full_name()


class RouteStopSerializer(serializers.ModelSerializer):
    class Meta:
        model = RouteStop
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class RouteSerializer(serializers.ModelSerializer):
    stops = RouteStopSerializer(many=True, read_only=True)
    bus_number = serializers.CharField(source="bus.bus_number", read_only=True)
    assigned_students_count = serializers.SerializerMethodField()

    class Meta:
        model = Route
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_assigned_students_count(self, obj):
        return obj.student_assignments.filter(is_active=True).count()


class GPSLocationSerializer(serializers.ModelSerializer):
    is_stale = serializers.SerializerMethodField()
    seconds_ago = serializers.SerializerMethodField()

    class Meta:
        model = GPSLocation
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_seconds_ago(self, obj):
        return max(0, int((timezone.now() - obj.recorded_at).total_seconds()))

    def get_is_stale(self, obj):
        return (timezone.now() - obj.recorded_at).total_seconds() > STALE_AFTER_SECONDS


class BusSerializer(serializers.ModelSerializer):
    driver_name = serializers.SerializerMethodField()
    driver_phone = serializers.SerializerMethodField()
    active_trip = serializers.SerializerMethodField()
    latest_location = serializers.SerializerMethodField()
    routes = RouteSerializer(many=True, read_only=True)

    class Meta:
        model = Bus
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_driver_name(self, obj):
        return obj.driver.user.get_full_name() if obj.driver else ""

    def get_driver_phone(self, obj):
        return obj.driver.user.phone if obj.driver else ""

    def get_active_trip(self, obj):
        trip = obj.trips.filter(status__in=["ACTIVE", "DELAYED", "EMERGENCY"]).first()
        if not trip:
            return None
        return {
            "id": str(trip.id),
            "route_id": str(trip.route_id),
            "route_name": trip.route.name,
            "shift": trip.shift,
            "status": trip.status,
            "started_at": trip.started_at.isoformat(),
        }

    def get_latest_location(self, obj):
        loc = obj.gps_locations.first()
        if not loc:
            return None
        secs = max(0, int((timezone.now() - loc.recorded_at).total_seconds()))
        active_trip = obj.trips.filter(status__in=["ACTIVE", "DELAYED", "EMERGENCY"]).first()
        eta_min = None
        if active_trip:
            stop = active_trip.route.stops.order_by("-sequence").first()
            if stop:
                dist = _haversine_km(loc.latitude, loc.longitude, stop.latitude, stop.longitude)
                speed = float(loc.speed_kmh) if loc.speed_kmh and loc.speed_kmh > 5 else 25.0
                eta_min = round((dist / speed) * 60)
        return {
            "latitude": float(loc.latitude),
            "longitude": float(loc.longitude),
            "speed_kmh": float(loc.speed_kmh) if loc.speed_kmh is not None else None,
            "source": loc.source,
            "recorded_at": loc.recorded_at.isoformat(),
            "seconds_ago": secs,
            "is_stale": secs > STALE_AFTER_SECONDS or not bool(active_trip),
            "is_live": bool(active_trip) and secs <= STALE_AFTER_SECONDS and loc.source == "DEVICE_GPS",
            "eta_minutes": eta_min,
        }


class StudentTransportAssignmentSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    route_name = serializers.CharField(source="route.name", read_only=True)
    bus_number = serializers.CharField(source="bus.bus_number", read_only=True)
    stop_name = serializers.CharField(source="stop.name", read_only=True)

    class Meta:
        model = StudentTransportAssignment
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class BusTripSerializer(serializers.ModelSerializer):
    bus_number = serializers.CharField(source="bus.bus_number", read_only=True)
    route_name = serializers.CharField(source="route.name", read_only=True)
    driver_name = serializers.SerializerMethodField()

    class Meta:
        model = BusTrip
        fields = "__all__"
        read_only_fields = ["id", "school", "started_at", "ended_at", "created_at", "updated_at"]

    def get_driver_name(self, obj):
        return obj.driver.user.get_full_name()


class EmergencyAlertSerializer(serializers.ModelSerializer):
    driver_name = serializers.SerializerMethodField()
    bus_number = serializers.CharField(source="bus_trip.bus.bus_number", read_only=True)

    class Meta:
        model = EmergencyAlert
        fields = "__all__"
        read_only_fields = ["id", "school", "driver", "resolved_by", "created_at", "updated_at"]

    def get_driver_name(self, obj):
        return obj.driver.user.get_full_name()


class TripParticipantSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    section_label = serializers.SerializerMethodField()

    class Meta:
        model = TripParticipant
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.student.section)


class TripAttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    marked_by_name = serializers.SerializerMethodField()

    class Meta:
        model = TripAttendance
        fields = "__all__"
        read_only_fields = ["id", "school", "marked_by", "marked_at", "created_at", "updated_at"]

    def get_marked_by_name(self, obj):
        return obj.marked_by.get_full_name() if obj.marked_by else ""


class SchoolTripSerializer(serializers.ModelSerializer):
    bus_number = serializers.CharField(source="bus.bus_number", read_only=True)
    lead_teacher_name = serializers.SerializerMethodField()
    participant_count = serializers.SerializerMethodField()
    participants = TripParticipantSerializer(many=True, read_only=True)
    trip_attendance = TripAttendanceSerializer(many=True, read_only=True)

    class Meta:
        model = SchoolTrip
        fields = "__all__"
        read_only_fields = ["id", "school", "created_by", "approved_by", "created_at", "updated_at"]

    def get_lead_teacher_name(self, obj):
        return obj.lead_teacher.user.get_full_name() if obj.lead_teacher else ""

    def get_participant_count(self, obj):
        return obj.participants.count()


# -------- VIEWSETS --------

def _get_accessible_bus_ids(user):
    if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
        return None
    if user.role == DRIVER:
        dp = getattr(user, "driver_profile", None)
        return set(Bus.objects.filter(driver=dp).values_list("id", flat=True)) if dp else set()
    if user.role == PARENT:
        sids = get_parent_student_ids(user)
        return set(StudentTransportAssignment.objects.filter(student_id__in=sids, is_active=True).values_list("bus_id", flat=True))
    if user.role == STUDENT:
        st = getattr(user, "student_record", None)
        return set(StudentTransportAssignment.objects.filter(student=st, is_active=True).values_list("bus_id", flat=True)) if st else set()
    return set()


class DriverViewSet(TenantModelViewSet):
    queryset = DriverProfile.objects.select_related("user").all()
    serializer_class = DriverProfileSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        if self.request.user.role == DRIVER:
            return qs.filter(user=self.request.user)
        return qs.none()


class BusViewSet(TenantModelViewSet):
    queryset = Bus.objects.select_related("driver__user").prefetch_related("routes__stops", "trips", "gps_locations").all()
    serializer_class = BusSerializer
    filterset_fields = ["status"]
    search_fields = ["bus_number", "registration_plate", "driver__user__first_name"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = _get_accessible_bus_ids(self.request.user)
        if allowed is not None:
            return qs.filter(id__in=allowed)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only management can manage buses.")
        return super().perform_create(serializer)

    @action(detail=True, methods=["get"], url_path="history")
    def location_history(self, request, pk=None):
        bus = self.get_object()
        locs = bus.gps_locations.all()[:100]
        return Response(GPSLocationSerializer(locs, many=True).data)


class RouteViewSet(TenantModelViewSet):
    queryset = Route.objects.select_related("bus").prefetch_related("stops").all()
    serializer_class = RouteSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = _get_accessible_bus_ids(self.request.user)
        if allowed is not None:
            return qs.filter(bus_id__in=allowed)
        return qs


class RouteStopViewSet(TenantModelViewSet):
    queryset = RouteStop.objects.select_related("route").all()
    serializer_class = RouteStopSerializer
    filterset_fields = ["route"]


class StudentTransportViewSet(TenantModelViewSet):
    queryset = StudentTransportAssignment.objects.select_related("student", "route", "bus", "stop").all()
    serializer_class = StudentTransportAssignmentSerializer
    filterset_fields = ["route", "bus", "student", "is_active"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = get_accessible_student_ids(self.request.user)
        if allowed is not None:
            return qs.filter(student_id__in=allowed)
        return qs


class BusTripViewSet(TenantModelViewSet):
    queryset = BusTrip.objects.select_related("bus", "route", "driver__user").all()
    serializer_class = BusTripSerializer
    filterset_fields = ["bus", "route", "status", "shift"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = _get_accessible_bus_ids(self.request.user)
        if allowed is not None:
            return qs.filter(bus_id__in=allowed)
        return qs

    @action(detail=False, methods=["post"], url_path="start-trip")
    def start_trip(self, request):
        user = request.user
        if user.role not in (DRIVER, PRINCIPAL, ADMIN, SUPER_ADMIN):
            raise PermissionDenied("Only assigned drivers or management can start trips.")
        bus = Bus.objects.filter(id=request.data.get("bus"), school=user.school).first()
        route = Route.objects.filter(id=request.data.get("route"), school=user.school).first()
        if not bus or not route:
            return Response({"detail": "Bus and Route are required."}, status=400)
        if user.role == DRIVER:
            dp = getattr(user, "driver_profile", None)
            if not dp or bus.driver_id != dp.id:
                raise PermissionDenied("You may only start trips for your assigned bus.")
            driver = dp
        else:
            driver = bus.driver
            if not driver:
                return Response({"detail": "No driver assigned to this bus."}, status=400)

        existing = BusTrip.objects.filter(bus=bus, status__in=["ACTIVE", "DELAYED", "EMERGENCY"]).first()
        if existing:
            return Response(self.get_serializer(existing).data)

        trip = BusTrip.objects.create(
            school=bus.school,
            bus=bus,
            route=route,
            driver=driver,
            shift=request.data.get("shift", BusTrip.Shift.MORNING_PICKUP),
            status=BusTrip.Status.ACTIVE,
            notes=str(request.data.get("notes", ""))[:255],
        )
        # Notify linked parents
        for assign in StudentTransportAssignment.objects.select_related("student").filter(bus=bus, is_active=True):
            for link in assign.student.parent_links.select_related("parent__user"):
                Notification.objects.create(
                    school=bus.school,
                    recipient=link.parent.user,
                    title=f"Bus {bus.bus_number} Trip Started",
                    message=f"{route.name} ({trip.get_shift_display()}) has departed. Track live location in Transport.",
                    category="TRANSPORT",
                    link_url="/transport",
                )
        record_audit(request, "START_BUS_TRIP", "BusTrip", trip.pk, f"Started trip for {bus.bus_number} on {route.name}")
        return Response(self.get_serializer(trip).data, status=201)

    @action(detail=True, methods=["post"], url_path="end-trip")
    def end_trip(self, request, pk=None):
        trip = self.get_object()
        if request.user.role == DRIVER and trip.driver.user_id != request.user.id:
            raise PermissionDenied("Only the assigned driver can end this trip.")
        trip.status = BusTrip.Status.COMPLETED
        trip.ended_at = timezone.now()
        trip.save(update_fields=["status", "ended_at", "updated_at"])
        _broadcast_bus(trip.school_id, trip.bus_id, {"type": "TRIP_ENDED", "trip_id": str(trip.id), "bus_id": str(trip.bus_id)})
        record_audit(request, "END_BUS_TRIP", "BusTrip", trip.pk, f"Ended trip for {trip.bus.bus_number} (GPS duty closed)")
        return Response(self.get_serializer(trip).data)

    @action(detail=True, methods=["post"], url_path="update-status")
    def update_status(self, request, pk=None):
        trip = self.get_object()
        if request.user.role == DRIVER and trip.driver.user_id != request.user.id:
            raise PermissionDenied("Forbidden")
        st = request.data.get("status")
        if st not in ("ACTIVE", "DELAYED", "EMERGENCY", "COMPLETED"):
            return Response({"detail": "Invalid status."}, status=400)
        trip.status = st
        trip.notes = str(request.data.get("notes", trip.notes))[:255]
        if st == "COMPLETED":
            trip.ended_at = timezone.now()
        trip.save()
        _broadcast_bus(trip.school_id, trip.bus_id, {"type": "STATUS_CHANGE", "status": st, "notes": trip.notes})
        return Response(self.get_serializer(trip).data)

    @action(detail=True, methods=["post"], url_path="ping-gps")
    def ping_gps(self, request, pk=None):
        """
        Accept timestamped GPS updates ONLY while the trip is ACTIVE/DELAYED/EMERGENCY.
        Automatically rejects location pings once duty ends.
        """
        trip = self.get_object()
        if request.user.role == DRIVER and trip.driver.user_id != request.user.id:
            raise PermissionDenied("Only the assigned driver can broadcast GPS for this trip.")
        if request.user.role not in (DRIVER, PRINCIPAL, ADMIN, SUPER_ADMIN):
            raise PermissionDenied("Forbidden")
        if trip.status == BusTrip.Status.COMPLETED:
            return Response({"detail": "Trip has ended. GPS sharing is blocked outside active duty."}, status=409)

        lat = request.data.get("latitude")
        lng = request.data.get("longitude")
        if lat is None or lng is None:
            return Response({"detail": "latitude and longitude are required."}, status=400)
        if not (-90 <= float(lat) <= 90 and -180 <= float(lng) <= 180):
            return Response({"detail": "Invalid coordinates."}, status=400)

        source = request.data.get("source", GPSLocation.Source.DEVICE_GPS)
        if source not in ("DEVICE_GPS", "SIMULATED_TEST"):
            source = GPSLocation.Source.DEVICE_GPS

        loc = GPSLocation.objects.create(
            school=trip.school,
            bus=trip.bus,
            bus_trip=trip,
            latitude=lat,
            longitude=lng,
            speed_kmh=request.data.get("speed_kmh"),
            heading=request.data.get("heading"),
            accuracy_meters=request.data.get("accuracy_meters"),
            source=source,
            recorded_at=timezone.now(),
        )
        payload = {
            "type": "GPS_LOCATION",
            "bus_id": str(trip.bus_id),
            "trip_id": str(trip.id),
            "latitude": float(loc.latitude),
            "longitude": float(loc.longitude),
            "speed_kmh": float(loc.speed_kmh) if loc.speed_kmh is not None else None,
            "source": loc.source,
            "recorded_at": loc.recorded_at.isoformat(),
            "is_stale": False,
            "is_live": loc.source == "DEVICE_GPS",
        }
        _broadcast_bus(trip.school_id, trip.bus_id, payload)
        return Response(payload, status=201)

    @action(detail=True, methods=["post"], url_path="emergency")
    def trigger_emergency(self, request, pk=None):
        trip = self.get_object()
        if request.user.role == DRIVER and trip.driver.user_id != request.user.id:
            raise PermissionDenied("Forbidden")
        trip.status = BusTrip.Status.EMERGENCY
        trip.save(update_fields=["status", "updated_at"])
        alert = EmergencyAlert.objects.create(
            school=trip.school,
            bus_trip=trip,
            driver=trip.driver,
            message=str(request.data.get("message", "Emergency alert triggered by driver"))[:255],
            latitude=request.data.get("latitude"),
            longitude=request.data.get("longitude"),
        )
        _broadcast_bus(trip.school_id, trip.bus_id, {"type": "EMERGENCY", "message": alert.message, "trip_id": str(trip.id)})
        # Notify all principals & admins immediately
        from apps.accounts.models import User
        for mgr in User.objects.filter(school=trip.school, role__in=[PRINCIPAL, ADMIN]):
            Notification.objects.create(
                school=trip.school,
                recipient=mgr,
                title=f"EMERGENCY: Bus {trip.bus.bus_number}",
                message=alert.message,
                category="EMERGENCY",
                link_url="/transport",
            )
        record_audit(request, "EMERGENCY_ALERT", "BusTrip", trip.pk, f"Emergency on bus {trip.bus.bus_number}: {alert.message}")
        return Response(EmergencyAlertSerializer(alert).data, status=201)


class EmergencyAlertViewSet(TenantModelViewSet):
    queryset = EmergencyAlert.objects.select_related("bus_trip__bus", "driver__user").all()
    serializer_class = EmergencyAlertSerializer


class SchoolTripViewSet(TenantModelViewSet):
    queryset = SchoolTrip.objects.select_related("bus", "lead_teacher__user", "approved_by").prefetch_related(
        "participants__student__section__class_level", "trip_attendance__student", "trip_attendance__marked_by"
    ).all()
    serializer_class = SchoolTripSerializer
    filterset_fields = ["status", "bus", "lead_teacher"]

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only staff can create field trips.")
        initial_status = SchoolTrip.Status.APPROVED if self.request.user.role in (PRINCIPAL, SUPER_ADMIN) else SchoolTrip.Status.PENDING_APPROVAL
        return serializer.save(
            school=self.get_school(),
            created_by=self.request.user,
            status=initial_status,
            approved_by=self.request.user if initial_status == SchoolTrip.Status.APPROVED else None,
        )

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL):
            raise PermissionDenied("Only the Principal can approve school trips.")
        trip = self.get_object()
        trip.status = SchoolTrip.Status.APPROVED
        trip.approved_by = request.user
        trip.save(update_fields=["status", "approved_by", "updated_at"])
        record_audit(request, "APPROVE_TRIP", "SchoolTrip", trip.pk, f"Approved trip: {trip.title}")
        return Response(self.get_serializer(trip).data)

    @action(detail=True, methods=["post"], url_path="add-participants")
    def add_participants(self, request, pk=None):
        trip = self.get_object()
        student_ids = request.data.get("student_ids", [])
        added = 0
        for sid in student_ids:
            st = Student.objects.filter(id=sid, school=trip.school).first()
            if st:
                _, created = TripParticipant.objects.get_or_create(school=trip.school, trip=trip, student=st)
                if created:
                    added += 1
        return Response({"added": added, "total": trip.participants.count()})

    @action(detail=True, methods=["post"], url_path="mark-stage-attendance")
    def mark_stage_attendance(self, request, pk=None):
        """Record Departure / Destination / Return trip attendance strictly separate from classroom attendance."""
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Not authorized to mark trip attendance.")
        trip = self.get_object()
        stage = request.data.get("stage")
        if stage not in ("DEPARTURE", "DESTINATION", "RETURN"):
            return Response({"detail": "stage must be DEPARTURE, DESTINATION, or RETURN."}, status=400)
        entries = request.data.get("entries", [])
        saved = 0
        for item in entries:
            st = Student.objects.filter(id=item.get("student"), school=trip.school).first()
            if not st:
                continue
            status_val = item.get("status", "PRESENT")
            if status_val not in ("PRESENT", "ABSENT"):
                continue
            TripAttendance.objects.update_or_create(
                school=trip.school,
                trip=trip,
                student=st,
                stage=stage,
                defaults={
                    "status": status_val,
                    "marked_by": request.user,
                    "note": str(item.get("note", ""))[:160],
                },
            )
            saved += 1
        if stage == "DEPARTURE" and trip.status == SchoolTrip.Status.APPROVED:
            trip.status = SchoolTrip.Status.IN_PROGRESS
            trip.save(update_fields=["status"])
        elif stage == "RETURN":
            trip.status = SchoolTrip.Status.COMPLETED
            trip.save(update_fields=["status"])
        record_audit(request, "TRIP_ATTENDANCE", "SchoolTrip", trip.pk, f"Marked {stage} attendance ({saved} students) on {trip.title}")
        return Response({"stage": stage, "saved": saved, "trip_status": trip.status})
