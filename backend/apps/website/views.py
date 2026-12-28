from rest_framework import permissions, serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.comms.models import Notice, SchoolEvent
from apps.core.models import School
from apps.core.permissions import ADMIN, PRINCIPAL, SUPER_ADMIN, TenantModelViewSet

from .models import AdmissionInquiry, GalleryItem, SchoolWebsiteConfig


class SchoolWebsiteConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolWebsiteConfig
        fields = "__all__"
        read_only_fields = ["id", "school", "updated_at"]


class GalleryItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = GalleryItem
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class AdmissionInquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = AdmissionInquiry
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class PublicSchoolSiteView(APIView):
    """Unauthenticated public-facing website data endpoint scoped by school slug."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        school = School.objects.filter(slug=slug, status__in=["ACTIVE", "TRIAL"]).first()
        if not school:
            return Response({"detail": "School website not found."}, status=404)
        cfg, _ = SchoolWebsiteConfig.objects.get_or_create(
            school=school,
            defaults={"contact_email": school.email, "contact_phone": school.phone},
        )
        events = list(
            SchoolEvent.objects.filter(school=school, is_public=True).order_by("start_date").values(
                "id", "title", "category", "description", "start_date", "location"
            )[:8]
        )
        announcements = list(
            Notice.objects.filter(
                school=school, audience="SCHOOL", is_published=True, is_approved=True
            ).order_by("-created_at").values("id", "title", "content", "priority", "created_at")[:6]
        )
        gallery = list(
            GalleryItem.objects.filter(school=school, is_published=True).values(
                "id", "title", "category", "caption", "image_url", "image"
            )[:12]
        )
        return Response({
            "school": {
                "name": school.name,
                "slug": school.slug,
                "code": school.code,
                "email": school.email,
                "phone": school.phone,
                "address": school.address,
                "city": school.city,
                "state": school.state,
                "country": school.country,
                "is_demo": school.is_demo,
                "academic_year_label": school.academic_year_label,
            },
            "config": SchoolWebsiteConfigSerializer(cfg).data,
            "events": events,
            "announcements": announcements,
            "gallery": gallery,
        })


class PublicAdmissionInquiryView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, slug):
        school = School.objects.filter(slug=slug, status__in=["ACTIVE", "TRIAL"]).first()
        if not school:
            return Response({"detail": "School not found."}, status=404)
        ser = AdmissionInquirySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        inquiry = ser.save(school=school)
        return Response({"id": str(inquiry.id), "detail": "Admission inquiry submitted to school office."}, status=status.HTTP_201_CREATED)


class MySchoolWebsiteConfigView(APIView):
    def get(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only management can access Website CMS.")
        cfg, _ = SchoolWebsiteConfig.objects.get_or_create(
            school=request.user.school,
            defaults={"contact_email": request.user.school.email, "contact_phone": request.user.school.phone},
        )
        return Response(SchoolWebsiteConfigSerializer(cfg).data)

    def patch(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only management can edit Website CMS.")
        cfg, _ = SchoolWebsiteConfig.objects.get_or_create(school=request.user.school)
        ser = SchoolWebsiteConfigSerializer(cfg, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)


class GalleryItemViewSet(TenantModelViewSet):
    queryset = GalleryItem.objects.all()
    serializer_class = GalleryItemSerializer


class AdmissionInquiryViewSet(TenantModelViewSet):
    queryset = AdmissionInquiry.objects.all()
    serializer_class = AdmissionInquirySerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return AdmissionInquiry.objects.none()
        return super().get_queryset()
