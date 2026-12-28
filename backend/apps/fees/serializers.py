from rest_framework import serializers
from .models import FeeDiscount, FeeInstallment, FeeStructure, Payment, StudentFee


class FeeStructureSerializer(serializers.ModelSerializer):
    class_level_name = serializers.CharField(source="class_level.name", read_only=True)

    class Meta:
        model = FeeStructure
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class FeeDiscountSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeDiscount
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class FeeInstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeInstallment
        fields = "__all__"
        read_only_fields = ["id", "school", "created_at", "updated_at"]


class PaymentSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    fee_title = serializers.CharField(source="student_fee.title", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = "__all__"
        read_only_fields = ["id", "school", "receipt_number", "student", "recorded_by", "created_at", "updated_at"]

    def get_recorded_by_name(self, obj):
        return obj.recorded_by.get_full_name() if obj.recorded_by else "Sandbox Gateway"


class StudentFeeSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source="student.full_name", read_only=True)
    student_code = serializers.CharField(source="student.student_code", read_only=True)
    section_label = serializers.SerializerMethodField()
    discount_name = serializers.CharField(source="discount.name", read_only=True)
    balance = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    installments = FeeInstallmentSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta:
        model = StudentFee
        fields = "__all__"
        read_only_fields = ["id", "school", "discount_amount", "net_amount", "paid_amount", "status", "created_at", "updated_at"]

    def get_section_label(self, obj):
        return str(obj.student.section)
