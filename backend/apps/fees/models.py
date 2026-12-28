import uuid
from decimal import Decimal
from django.conf import settings
from django.db import models

from apps.academics.models import ClassLevel, Student
from apps.core.models import TenantModel


class FeeStructure(TenantModel):
    class Frequency(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        TERM = "TERM", "Per Term"
        ANNUAL = "ANNUAL", "Annual"
        ONE_TIME = "ONE_TIME", "One Time"

    name = models.CharField(max_length=120)
    class_level = models.ForeignKey(
        ClassLevel, on_delete=models.SET_NULL, null=True, blank=True, related_name="fee_structures"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    frequency = models.CharField(max_length=16, choices=Frequency.choices, default=Frequency.QUARTERLY)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.amount})"


class FeeDiscount(TenantModel):
    name = models.CharField(max_length=120)
    discount_type = models.CharField(
        max_length=16,
        choices=[("PERCENT", "Percentage"), ("FIXED", "Fixed Amount")],
        default="PERCENT",
    )
    value = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.value}{'%' if self.discount_type == 'PERCENT' else ''})"


class StudentFee(TenantModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PARTIAL = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="fee_records")
    fee_structure = models.ForeignKey(
        FeeStructure, on_delete=models.PROTECT, null=True, blank=True, related_name="student_fees"
    )
    title = models.CharField(max_length=160)
    base_amount = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.ForeignKey(FeeDiscount, on_delete=models.SET_NULL, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    net_amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    due_date = models.DateField(db_index=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["school", "status", "due_date"])]
        ordering = ["-due_date", "student__full_name"]

    @property
    def balance(self):
        return max(Decimal("0.00"), self.net_amount - self.paid_amount)

    def recalculate(self):
        if self.discount:
            if self.discount.discount_type == "PERCENT":
                self.discount_amount = (self.base_amount * self.discount.value / Decimal("100")).quantize(Decimal("0.01"))
            else:
                self.discount_amount = min(self.base_amount, self.discount.value)
        self.net_amount = max(Decimal("0.00"), self.base_amount - self.discount_amount)
        if self.paid_amount >= self.net_amount:
            self.status = self.Status.PAID
        elif self.paid_amount > 0:
            self.status = self.Status.PARTIAL
        else:
            from datetime import date
            self.status = self.Status.OVERDUE if self.due_date and self.due_date < date.today() else self.Status.PENDING

    def save(self, *args, **kwargs):
        self.recalculate()
        super().save(*args, **kwargs)


class FeeInstallment(TenantModel):
    student_fee = models.ForeignKey(StudentFee, on_delete=models.CASCADE, related_name="installments")
    installment_number = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()
    is_paid = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student_fee", "installment_number"], name="uniq_fee_installment_no"
            )
        ]
        ordering = ["installment_number"]


class Payment(TenantModel):
    """
    Stores verified payment ledger entries and receipts.
    NEVER stores raw card numbers, CVVs, or payment secrets.
    """

    class Mode(models.TextChoices):
        CASH = "CASH", "Cash"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
        UPI_SANDBOX = "UPI_SANDBOX", "UPI (Sandbox)"
        CARD_SANDBOX = "CARD_SANDBOX", "Card (Sandbox Gateway)"
        CHEQUE = "CHEQUE", "Cheque"

    class Status(models.TextChoices):
        INITIATED = "INITIATED", "Initiated"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    student_fee = models.ForeignKey(StudentFee, on_delete=models.CASCADE, related_name="payments")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="payments")
    receipt_number = models.CharField(max_length=48, unique=True, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.CASH)
    gateway_mode = models.CharField(
        max_length=16,
        choices=[("OFFLINE", "Offline / Manual"), ("SANDBOX", "Sandbox Gateway"), ("LIVE", "Live Gateway")],
        default="SANDBOX",
    )
    gateway_reference = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUCCESS)
    paid_at = models.DateTimeField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-paid_at"]

    @staticmethod
    def generate_receipt(school_code: str) -> str:
        return f"RCP-{school_code}-{uuid.uuid4().hex[:8].upper()}"
