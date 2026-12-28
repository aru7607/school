from django.conf import settings
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.core.adapters import NotificationAdapter
from apps.core.permissions import (
    ACCOUNTANT,
    ADMIN,
    IsSchoolMember,
    PRINCIPAL,
    SUPER_ADMIN,
    TenantModelViewSet,
    record_audit,
)

from .models import ParentProfile, PasswordResetToken, StaffProfile, TeacherProfile, User
from .serializers import (
    ChangePasswordSerializer,
    ForgotPasswordSerializer,
    ParentProfileSerializer,
    ResetPasswordSerializer,
    SchoolOSTokenObtainPairSerializer,
    StaffProfileSerializer,
    TeacherProfileSerializer,
    UserSerializer,
)


class LoginView(TokenObtainPairView):
    serializer_class = SchoolOSTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request, *args, **kwargs):
        resp = super().post(request, *args, **kwargs)
        if resp.status_code == 200:
            user = User.objects.filter(email=(request.data.get("email") or "").lower()).first()
            if user:
                record_audit(request, "LOGIN", "User", user.pk, f"User logged in: {user.email}", school=user.school)
        return resp


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LogoutView(APIView):
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass
        record_audit(request, "LOGOUT", "User", request.user.pk, f"User logged out: {request.user.email}")
        return Response({"detail": "Logged out successfully."})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        ser = UserSerializer(request.user, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        record_audit(request, "PROFILE_UPDATE", "User", request.user.pk, "Updated own profile")
        return Response(ser.data)


class ChangePasswordView(APIView):
    def post(self, request):
        ser = ChangePasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if not request.user.check_password(ser.validated_data["current_password"]):
            return Response({"detail": "Current password is incorrect."}, status=400)
        request.user.set_password(ser.validated_data["new_password"])
        request.user.must_change_password = False
        request.user.save(update_fields=["password", "must_change_password"])
        record_audit(request, "PASSWORD_CHANGE", "User", request.user.pk, "Changed password")
        return Response({"detail": "Password updated successfully."})


class ForgotPasswordView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        ser = ForgotPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].lower()
        user = User.objects.filter(email=email, is_active=True).first()
        response_data = {
            "detail": "If an account exists for that email, password reset instructions have been issued.",
            "delivery_mode": settings.EMAIL_PROVIDER,
        }
        if user:
            tok = PasswordResetToken.issue_for(user)
            if user.school:
                NotificationAdapter.send_email(
                    user.school,
                    user.email,
                    "SchoolOS Password Reset Request",
                    f"Reset token: {tok.token} (expires in 60 minutes).",
                )
            if settings.DEMO_MODE or settings.DEBUG:
                response_data["dev_reset_token"] = tok.token
                response_data["dev_note"] = "Token exposed only because DEMO_MODE/DEBUG is enabled."
        return Response(response_data)


class ResetPasswordView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        ser = ResetPasswordSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        tok = PasswordResetToken.objects.select_related("user").filter(token=ser.validated_data["token"]).first()
        if not tok or not tok.is_valid():
            return Response({"detail": "Reset token is invalid or expired."}, status=400)
        tok.user.set_password(ser.validated_data["new_password"])
        tok.user.save(update_fields=["password"])
        tok.used_at = timezone.now()
        tok.save(update_fields=["used_at"])
        record_audit(request, "PASSWORD_RESET", "User", tok.user.pk, "Reset password via token", school=tok.user.school)
        return Response({"detail": "Password has been reset. You can now sign in."})


class DemoCredentialsView(APIView):
    """Returns fictional demo logins only when DEMO_MODE is explicitly enabled."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        if not settings.DEMO_MODE:
            return Response({"enabled": False, "accounts": []})
        return Response(
            {
                "enabled": True,
                "notice": "All demo accounts and school records are 100% fictional.",
                "default_password": "Password@123",
                "accounts": [
                    {"role": "SUPER_ADMIN", "label": "Platform Super Admin", "email": "superadmin@schoolos.demo", "school": "All Schools"},
                    {"role": "PRINCIPAL", "label": "School Principal", "email": "principal@greenfield.demo", "school": "Greenfield Public Academy"},
                    {"role": "ADMIN", "label": "School Administrator", "email": "admin@greenfield.demo", "school": "Greenfield Public Academy"},
                    {"role": "ACCOUNTANT", "label": "Accountant", "email": "accountant@greenfield.demo", "school": "Greenfield Public Academy"},
                    {"role": "TEACHER", "label": "Teacher (Class 10-A / 9-A)", "email": "teacher1@greenfield.demo", "school": "Greenfield Public Academy"},
                    {"role": "PARENT", "label": "Parent (Linked Student)", "email": "parent1@greenfield.demo", "school": "Greenfield Public Academy"},
                    {"role": "STUDENT", "label": "Student (Class 10-A)", "email": "student1@greenfield.demo", "school": "Greenfield Public Academy"},
                    {"role": "DRIVER", "label": "Transport Driver (Bus #1)", "email": "driver1@greenfield.demo", "school": "Greenfield Public Academy"},
                ],
            }
        )


class TeacherViewSet(TenantModelViewSet):
    queryset = TeacherProfile.objects.select_related("user").all()
    serializer_class = TeacherProfileSerializer
    search_fields = ["employee_code", "user__first_name", "user__last_name", "user__email", "department", "specialization"]
    filterset_fields = ["department", "is_active"]

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return qs
        if user.role == "TEACHER":
            return qs.filter(user=user)
        return qs.none()

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only Principal or Admin can add teachers.")
        return super().perform_create(serializer)


class StaffViewSet(TenantModelViewSet):
    queryset = StaffProfile.objects.select_related("user").all()
    serializer_class = StaffProfileSerializer
    search_fields = ["employee_code", "designation", "user__first_name", "user__last_name", "user__email"]
    filterset_fields = ["category", "is_active"]

    def get_queryset(self):
        user = self.request.user
        if user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return StaffProfile.objects.none()
        return super().get_queryset()

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only Principal or Admin can add staff.")
        return super().perform_create(serializer)


class ParentViewSet(TenantModelViewSet):
    queryset = ParentProfile.objects.select_related("user").all()
    serializer_class = ParentProfileSerializer
    search_fields = ["user__first_name", "user__last_name", "user__email", "user__phone"]

    def get_queryset(self):
        user = self.request.user
        qs = super().get_queryset()
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return qs
        if user.role == "PARENT":
            return qs.filter(user=user)
        return qs.none()
