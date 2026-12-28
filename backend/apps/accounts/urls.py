from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ChangePasswordView,
    DemoCredentialsView,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    MeView,
    ParentViewSet,
    RefreshView,
    ResetPasswordView,
    StaffViewSet,
    TeacherViewSet,
)

router = DefaultRouter()
router.register("teachers", TeacherViewSet, basename="teacher")
router.register("staff", StaffViewSet, basename="staff")
router.register("parents", ParentViewSet, basename="parent")

urlpatterns = [
    path("login/", LoginView.as_view(), name="auth-login"),
    path("refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("forgot-password/", ForgotPasswordView.as_view(), name="auth-forgot-password"),
    path("reset-password/", ResetPasswordView.as_view(), name="auth-reset-password"),
    path("demo-credentials/", DemoCredentialsView.as_view(), name="auth-demo-credentials"),
    path("", include(router.urls)),
]
