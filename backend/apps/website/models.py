from django.db import models
from apps.core.models import School, TenantModel


class SchoolWebsiteConfig(models.Model):
    school = models.OneToOneField(School, on_delete=models.CASCADE, related_name="website_config")
    hero_headline = models.CharField(max_length=180, default="Empowering Curious Minds for Tomorrow")
    hero_subheadline = models.TextField(default="A modern K-12 campus blending academic rigor, character, and care.")
    about_text = models.TextField(blank=True)
    principal_message = models.TextField(blank=True)
    admissions_text = models.TextField(blank=True)
    admissions_open = models.BooleanField(default=True)
    academics_highlights = models.JSONField(default=list, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    office_hours = models.CharField(max_length=120, default="Mon–Sat, 8:00 AM – 3:30 PM")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Website: {self.school.name}"


class GalleryItem(TenantModel):
    title = models.CharField(max_length=140)
    category = models.CharField(max_length=60, default="Campus")
    caption = models.TextField(blank=True)
    image = models.ImageField(upload_to="website/gallery/", blank=True, null=True)
    image_url = models.CharField(max_length=300, blank=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class AdmissionInquiry(TenantModel):
    student_name = models.CharField(max_length=140)
    applying_for_class = models.CharField(max_length=60)
    parent_name = models.CharField(max_length=140)
    parent_email = models.EmailField()
    parent_phone = models.CharField(max_length=32)
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=16,
        choices=[("NEW", "New"), ("CONTACTED", "Contacted"), ("ADMITTED", "Admitted"), ("CLOSED", "Closed")],
        default="NEW",
    )

    class Meta:
        ordering = ["-created_at"]
