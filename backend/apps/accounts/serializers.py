from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import ParentProfile, StaffProfile, TeacherProfile, User


class SchoolOSTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = "email"

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["school_id"] = str(user.school_id) if user.school_id else None
        token["school_slug"] = user.school.slug if user.school else None
        token["full_name"] = user.get_full_name()
        return token

    def validate(self, attrs):
        email = (attrs.get("email") or "").strip().lower()
        attrs["email"] = email
        data = super().validate(attrs)
        if not self.user.is_active:
            raise serializers.ValidationError("This account is disabled.")
        if self.user.role != User.Role.SUPER_ADMIN and self.user.school and self.user.school.status == "SUSPENDED":
            raise serializers.ValidationError("This school tenant is currently suspended.")
        data["user"] = UserSerializer(self.user).data
        return data


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    school_name = serializers.CharField(source="school.name", read_only=True)
    school_slug = serializers.CharField(source="school.slug", read_only=True)
    is_demo_school = serializers.BooleanField(source="school.is_demo", read_only=True)
    teacher_profile_id = serializers.UUIDField(source="teacher_profile.id", read_only=True)
    parent_profile_id = serializers.UUIDField(source="parent_profile.id", read_only=True)
    student_id = serializers.SerializerMethodField()
    driver_profile_id = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "role",
            "school",
            "school_name",
            "school_slug",
            "is_demo_school",
            "avatar",
            "bio",
            "is_active",
            "is_verified",
            "notification_prefs",
            "teacher_profile_id",
            "parent_profile_id",
            "student_id",
            "driver_profile_id",
            "last_login",
            "created_at",
        ]
        read_only_fields = ["id", "email", "role", "school", "is_active", "is_verified", "last_login", "created_at"]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_student_id(self, obj):
        student = getattr(obj, "student_record", None)
        return str(student.id) if student else None

    def get_driver_profile_id(self, obj):
        driver = getattr(obj, "driver_profile", None)
        return str(driver.id) if driver else None


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(min_length=8)


class TeacherProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.SerializerMethodField()
    phone = serializers.CharField(source="user.phone", read_only=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    user_email = serializers.EmailField(write_only=True, required=False)
    user_phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False, min_length=8)
    assigned_sections_count = serializers.SerializerMethodField()

    class Meta:
        model = TeacherProfile
        fields = [
            "id",
            "school",
            "user",
            "email",
            "full_name",
            "phone",
            "employee_code",
            "department",
            "qualification",
            "specialization",
            "joining_date",
            "emergency_contact",
            "address",
            "is_active",
            "assigned_sections_count",
            "first_name",
            "last_name",
            "user_email",
            "user_phone",
            "password",
            "created_at",
        ]
        read_only_fields = ["id", "school", "user", "created_at"]

    def get_full_name(self, obj):
        return obj.user.get_full_name()

    def get_assigned_sections_count(self, obj):
        return obj.class_subjects.values("section").distinct().count()

    def create(self, validated_data):
        first_name = validated_data.pop("first_name", "")
        last_name = validated_data.pop("last_name", "")
        email = validated_data.pop("user_email", "").strip().lower()
        phone = validated_data.pop("user_phone", "")
        password = validated_data.pop("password", "Teacher@1234")
        school = validated_data.get("school")
        if not email:
            raise serializers.ValidationError({"user_email": "Email is required to create a teacher account."})
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name or "Teacher",
            last_name=last_name,
            phone=phone,
            role=User.Role.TEACHER,
            school=school,
        )
        return TeacherProfile.objects.create(user=user, **validated_data)

    def update(self, instance, validated_data):
        first_name = validated_data.pop("first_name", None)
        last_name = validated_data.pop("last_name", None)
        phone = validated_data.pop("user_phone", None)
        validated_data.pop("user_email", None)
        validated_data.pop("password", None)
        user_dirty = False
        if first_name is not None:
            instance.user.first_name = first_name
            user_dirty = True
        if last_name is not None:
            instance.user.last_name = last_name
            user_dirty = True
        if phone is not None:
            instance.user.phone = phone
            user_dirty = True
        if user_dirty:
            instance.user.save()
        return super().update(instance, validated_data)


class StaffProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.SerializerMethodField()
    role = serializers.CharField(source="user.role", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    user_email = serializers.EmailField(write_only=True, required=False)
    user_phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    user_role = serializers.ChoiceField(
        choices=[User.Role.ADMIN, User.Role.ACCOUNTANT, User.Role.PRINCIPAL, User.Role.DRIVER],
        write_only=True,
        required=False,
    )
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = StaffProfile
        fields = [
            "id",
            "school",
            "user",
            "email",
            "full_name",
            "role",
            "phone",
            "employee_code",
            "designation",
            "category",
            "joining_date",
            "emergency_contact",
            "is_active",
            "first_name",
            "last_name",
            "user_email",
            "user_phone",
            "user_role",
            "password",
            "created_at",
        ]
        read_only_fields = ["id", "school", "user", "created_at"]

    def get_full_name(self, obj):
        return obj.user.get_full_name()

    def create(self, validated_data):
        first_name = validated_data.pop("first_name", "Staff")
        last_name = validated_data.pop("last_name", "")
        email = validated_data.pop("user_email", "").strip().lower()
        phone = validated_data.pop("user_phone", "")
        role = validated_data.pop("user_role", User.Role.ADMIN)
        password = validated_data.pop("password", "Staff@1234")
        school = validated_data.get("school")
        if not email:
            raise serializers.ValidationError({"user_email": "Email is required."})
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            role=role,
            school=school,
        )
        return StaffProfile.objects.create(user=user, **validated_data)


class ParentProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.SerializerMethodField()
    phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = ParentProfile
        fields = ["id", "user", "email", "full_name", "phone", "occupation", "relation_default", "alternate_phone", "address"]

    def get_full_name(self, obj):
        return obj.user.get_full_name()
