from django.conf import settings
from django.db import models

from apps.academics.models import Student
from apps.accounts.models import TeacherProfile
from apps.core.models import TenantModel


class DriverProfile(TenantModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="driver_profile"
    )
    license_number = models.CharField(max_length=50)
    license_expiry = models.DateField(null=True, blank=True)
    badge_number = models.CharField(max_length=32, blank=True)
    emergency_contact = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "license_number"], name="uniq_driver_license")
        ]

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.license_number})"


class Bus(TenantModel):
    bus_number = models.CharField(max_length=30)
    registration_plate = models.CharField(max_length=30)
    capacity = models.PositiveSmallIntegerField(default=40)
    model_name = models.CharField(max_length=80, blank=True)
    driver = models.ForeignKey(
        DriverProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_buses"
    )
    gps_device_id = models.CharField(max_length=60, blank=True)
    status = models.CharField(
        max_length=16,
        choices=[("ACTIVE", "Active"), ("MAINTENANCE", "Maintenance"), ("INACTIVE", "Inactive")],
        default="ACTIVE",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "bus_number"], name="uniq_school_bus_number")
        ]
        ordering = ["bus_number"]

    def __str__(self):
        return f"{self.bus_number} ({self.registration_plate})"


class Route(TenantModel):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=24)
    bus = models.ForeignKey(Bus, on_delete=models.SET_NULL, null=True, blank=True, related_name="routes")
    start_point = models.CharField(max_length=140)
    end_point = models.CharField(max_length=140)
    distance_km = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    morning_start_time = models.TimeField(null=True, blank=True)
    afternoon_start_time = models.TimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["school", "code"], name="uniq_school_route_code")
        ]
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class RouteStop(TenantModel):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="stops")
    name = models.CharField(max_length=140)
    sequence = models.PositiveSmallIntegerField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    estimated_pickup_time = models.TimeField(null=True, blank=True)
    estimated_drop_time = models.TimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["route", "sequence"], name="uniq_route_stop_sequence")
        ]
        ordering = ["sequence"]


class StudentTransportAssignment(TenantModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="transport_assignments")
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="student_assignments")
    bus = models.ForeignKey(Bus, on_delete=models.SET_NULL, null=True, blank=True, related_name="student_assignments")
    stop = models.ForeignKey(RouteStop, on_delete=models.SET_NULL, null=True, blank=True, related_name="student_assignments")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "route"], name="uniq_student_route_assign")
        ]


class BusTrip(TenantModel):
    class Shift(models.TextChoices):
        MORNING_PICKUP = "MORNING_PICKUP", "Morning Pickup"
        AFTERNOON_DROP = "AFTERNOON_DROP", "Afternoon Drop"
        SPECIAL = "SPECIAL", "Special Duty"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active Duty"
        DELAYED = "DELAYED", "Delayed"
        EMERGENCY = "EMERGENCY", "Emergency"
        COMPLETED = "COMPLETED", "Completed"

    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="trips")
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="trips")
    driver = models.ForeignKey(DriverProfile, on_delete=models.CASCADE, related_name="trips")
    shift = models.CharField(max_length=20, choices=Shift.choices, default=Shift.MORNING_PICKUP)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-started_at"]


class GPSLocation(TenantModel):
    class Source(models.TextChoices):
        DEVICE_GPS = "DEVICE_GPS", "Device Geolocation (Live)"
        SIMULATED_TEST = "SIMULATED_TEST", "Simulated Demo Ping"

    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="gps_locations")
    bus_trip = models.ForeignKey(BusTrip, on_delete=models.CASCADE, related_name="gps_locations")
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    speed_kmh = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    heading = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    accuracy_meters = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.DEVICE_GPS)
    recorded_at = models.DateTimeField(db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["bus", "recorded_at"]),
            models.Index(fields=["bus_trip", "recorded_at"]),
        ]
        ordering = ["-recorded_at"]


class EmergencyAlert(TenantModel):
    bus_trip = models.ForeignKey(BusTrip, on_delete=models.CASCADE, related_name="emergency_alerts")
    driver = models.ForeignKey(DriverProfile, on_delete=models.CASCADE)
    message = models.CharField(max_length=255, default="Emergency alert triggered by driver")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class SchoolTrip(TenantModel):
    """Field trips & school events with attendance strictly separate from classroom attendance."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_APPROVAL = "PENDING_APPROVAL", "Pending Principal Approval"
        APPROVED = "APPROVED", "Approved"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    title = models.CharField(max_length=180)
    destination = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    departure_time = models.DateTimeField()
    return_time = models.DateTimeField()
    bus = models.ForeignKey(Bus, on_delete=models.SET_NULL, null=True, blank=True, related_name="school_trips")
    lead_teacher = models.ForeignKey(
        TeacherProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="led_trips"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_APPROVAL)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_trips"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="approved_trips"
    )

    class Meta:
        ordering = ["-departure_time"]


class TripParticipant(TenantModel):
    trip = models.ForeignKey(SchoolTrip, on_delete=models.CASCADE, related_name="participants")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="trip_participations")
    parent_consent = models.BooleanField(default=True)
    emergency_note = models.CharField(max_length=160, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["trip", "student"], name="uniq_trip_student_participant")
        ]


class TripAttendance(TenantModel):
    class Stage(models.TextChoices):
        DEPARTURE = "DEPARTURE", "Departure Check"
        DESTINATION = "DESTINATION", "Destination Check"
        RETURN = "RETURN", "Return Check"

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"

    trip = models.ForeignKey(SchoolTrip, on_delete=models.CASCADE, related_name="trip_attendance")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="trip_attendance")
    stage = models.CharField(max_length=16, choices=Stage.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PRESENT)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    marked_at = models.DateTimeField(auto_now=True)
    note = models.CharField(max_length=160, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["trip", "student", "stage"], name="uniq_trip_student_stage_attendance"
            )
        ]
        ordering = ["stage", "student__full_name"]
