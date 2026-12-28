import io
import uuid
from decimal import Decimal
import openpyxl
from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.academics.views import get_accessible_student_ids
from apps.core.permissions import (
    ACCOUNTANT,
    ADMIN,
    PARENT,
    PRINCIPAL,
    STUDENT,
    SUPER_ADMIN,
    TenantModelViewSet,
    record_audit,
)

from .models import FeeDiscount, FeeInstallment, FeeStructure, Payment, StudentFee
from .serializers import (
    FeeDiscountSerializer,
    FeeInstallmentSerializer,
    FeeStructureSerializer,
    PaymentSerializer,
    StudentFeeSerializer,
)


class FeeStructureViewSet(TenantModelViewSet):
    queryset = FeeStructure.objects.select_related("class_level").all()
    serializer_class = FeeStructureSerializer
    filterset_fields = ["class_level", "frequency", "is_active"]

    def get_queryset(self):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return FeeStructure.objects.none()
        return super().get_queryset()

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ACCOUNTANT):
            raise PermissionDenied("Only Accountant or Principal can modify fee structures.")
        return super().perform_create(serializer)


class FeeDiscountViewSet(TenantModelViewSet):
    queryset = FeeDiscount.objects.all()
    serializer_class = FeeDiscountSerializer

    def get_queryset(self):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return FeeDiscount.objects.none()
        return super().get_queryset()


class StudentFeeViewSet(TenantModelViewSet):
    queryset = StudentFee.objects.select_related(
        "student__section__class_level", "fee_structure", "discount"
    ).prefetch_related("installments", "payments").all()
    serializer_class = StudentFeeSerializer
    filterset_fields = ["student", "status", "student__section", "student__section__class_level"]
    search_fields = ["student__full_name", "student__student_code", "title"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return qs
        allowed = get_accessible_student_ids(user)
        if user.role in (PARENT, STUDENT) and allowed is not None:
            return qs.filter(student_id__in=allowed)
        return qs.none()

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ACCOUNTANT):
            raise PermissionDenied("Only Accountant or Principal can assign student fees.")
        return super().perform_create(serializer)

    @action(detail=True, methods=["post"], url_path="record-payment")
    def record_payment(self, request, pk=None):
        """Record an offline payment (Accountant/Principal) or an explicit SANDBOX payment test."""
        fee = self.get_object()
        user = request.user
        is_sandbox_req = bool(request.data.get("sandbox_checkout", False))

        if not is_sandbox_req and user.role not in (SUPER_ADMIN, PRINCIPAL, ACCOUNTANT):
            raise PermissionDenied("Only Accountant or Principal can record manual payments.")
        if is_sandbox_req and settings.PAYMENT_GATEWAY_MODE != "sandbox" and not settings.PAYMENT_GATEWAY_KEY_ID:
            return Response({"detail": "Real payment gateway is not configured."}, status=503)

        amount = Decimal(str(request.data.get("amount", "0")))
        if amount <= 0:
            return Response({"detail": "Payment amount must be greater than zero."}, status=400)
        if amount > fee.balance:
            return Response({"detail": f"Amount exceeds pending balance ({fee.balance})."}, status=400)

        mode = request.data.get("mode", "CARD_SANDBOX" if is_sandbox_req else "CASH")
        gateway_mode = "SANDBOX" if (is_sandbox_req or "SANDBOX" in mode) else "OFFLINE"

        with transaction.atomic():
            pay = Payment.objects.create(
                school=fee.school,
                student_fee=fee,
                student=fee.student,
                receipt_number=Payment.generate_receipt(fee.school.code),
                amount=amount,
                mode=mode,
                gateway_mode=gateway_mode,
                gateway_reference=f"SBX-{uuid.uuid4().hex[:10].upper()}" if gateway_mode == "SANDBOX" else request.data.get("gateway_reference", ""),
                status=Payment.Status.SUCCESS,
                paid_at=timezone.now(),
                recorded_by=user,
                remarks=str(request.data.get("remarks", "Sandbox simulated payment — no real money charged" if gateway_mode == "SANDBOX" else ""))[:255],
            )
            fee.paid_amount += amount
            fee.save()

            # Mark matching unpaid installments sequentially if covered
            running = fee.paid_amount
            for inst in fee.installments.all().order_by("installment_number"):
                if running >= inst.amount:
                    inst.is_paid = True
                    inst.save(update_fields=["is_paid"])
                    running -= inst.amount

        record_audit(
            request, "PAYMENT_RECORDED", "Payment", pay.pk,
            f"Recorded {gateway_mode} payment {pay.amount} ({pay.receipt_number}) for {fee.student.full_name}",
        )
        return Response({
            "payment": PaymentSerializer(pay).data,
            "student_fee": StudentFeeSerializer(fee).data,
            "sandbox_notice": (
                "Sandbox mode: no real card was charged and no card details were stored."
                if gateway_mode == "SANDBOX"
                else None
            ),
        })

    @action(detail=False, methods=["get"], url_path="report")
    def report(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            raise PermissionDenied("Not authorized for fee reports.")
        qs = self.get_queryset()
        totals = qs.aggregate(
            total_billed=Sum("net_amount"),
            total_collected=Sum("paid_amount"),
            total_discount=Sum("discount_amount"),
            paid_count=Count("id", filter=Q(status="PAID")),
            partial_count=Count("id", filter=Q(status="PARTIAL")),
            pending_count=Count("id", filter=Q(status="PENDING")),
            overdue_count=Count("id", filter=Q(status="OVERDUE")),
        )
        billed = float(totals["total_billed"] or 0)
        collected = float(totals["total_collected"] or 0)
        pending = max(0.0, billed - collected)
        return Response({
            "gateway_mode": settings.PAYMENT_GATEWAY_MODE,
            "gateway_is_sandbox": settings.PAYMENT_GATEWAY_MODE == "sandbox",
            "total_billed": round(billed, 2),
            "total_collected": round(collected, 2),
            "total_pending": round(pending, 2),
            "total_discount": round(float(totals["total_discount"] or 0), 2),
            "collection_rate": round(collected / billed * 100, 1) if billed else 0,
            "counts": {
                "paid": totals["paid_count"],
                "partial": totals["partial_count"],
                "pending": totals["pending_count"],
                "overdue": totals["overdue_count"],
            },
        })

    @action(detail=False, methods=["get"], url_path="export")
    def export_excel(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            raise PermissionDenied("Forbidden")
        qs = self.filter_queryset(self.get_queryset())[:5000]
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Fees"
        ws.append(["Student Code", "Student Name", "Class", "Title", "Base Amount", "Discount", "Net Amount", "Paid", "Balance", "Due Date", "Status"])
        for f in qs:
            ws.append([
                f.student.student_code, f.student.full_name, str(f.student.section), f.title,
                float(f.base_amount), float(f.discount_amount), float(f.net_amount),
                float(f.paid_amount), float(f.balance), str(f.due_date), f.status,
            ])
        out = io.BytesIO()
        wb.save(out)
        resp = HttpResponse(
            out.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="fee_report.xlsx"'
        return resp


class PaymentViewSet(TenantModelViewSet):
    queryset = Payment.objects.select_related("student", "student_fee", "recorded_by").all()
    serializer_class = PaymentSerializer
    filterset_fields = ["student", "mode", "gateway_mode", "status"]
    search_fields = ["receipt_number", "student__full_name", "gateway_reference"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
            return qs
        allowed = get_accessible_student_ids(user)
        if user.role in (PARENT, STUDENT) and allowed is not None:
            return qs.filter(student_id__in=allowed)
        return qs.none()

    @action(detail=True, methods=["get"], url_path="receipt")
    def receipt(self, request, pk=None):
        pay = self.get_object()
        return Response({
            "receipt_number": pay.receipt_number,
            "school": {"name": pay.school.name, "address": pay.school.address, "email": pay.school.email, "currency": pay.school.currency},
            "student": {"name": pay.student.full_name, "code": pay.student.student_code, "section": str(pay.student.section)},
            "fee_title": pay.student_fee.title,
            "amount_paid": float(pay.amount),
            "mode": pay.get_mode_display(),
            "gateway_mode": pay.gateway_mode,
            "gateway_reference": pay.gateway_reference,
            "paid_at": pay.paid_at.isoformat(),
            "status": pay.status,
            "remaining_balance": float(pay.student_fee.balance),
            "disclaimer": "Sandbox transaction — fictional demo data." if pay.gateway_mode == "SANDBOX" or pay.school.is_demo else "",
        })
