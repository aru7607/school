from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdmissionInquiryViewSet,
    GalleryItemViewSet,
    MySchoolWebsiteConfigView,
    PublicAdmissionInquiryView,
    PublicSchoolSiteView,
)

router = DefaultRouter()
router.register("gallery", GalleryItemViewSet, basename="gallery")
router.register("inquiries", AdmissionInquiryViewSet, basename="admission-inquiry")

urlpatterns = [
    path("public/<slug:slug>/", PublicSchoolSiteView.as_view(), name="public-school-site"),
    path("public/<slug:slug>/inquire/", PublicAdmissionInquiryView.as_view(), name="public-admission-inquiry"),
    path("cms/", MySchoolWebsiteConfigView.as_view(), name="website-cms"),
    path("", include(router.urls)),
]
