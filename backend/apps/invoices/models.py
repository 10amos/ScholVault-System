from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.core.models import SchoolScopedModel


class Invoice(SchoolScopedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        CANCELLED = "CANCELLED", "Cancelled"

    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    academic_session = models.ForeignKey(
        "academics.AcademicSession",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    term = models.ForeignKey(
        "academics.Term",
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    invoice_number = models.CharField(max_length=48)
    issue_date = models.DateField()
    due_date = models.DateField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    balance_due = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    class Meta:
        ordering = ["-issue_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "invoice_number"],
                name="invoices_unique_school_number",
            ),
            models.CheckConstraint(
                condition=Q(due_date__gte=F("issue_date")),
                name="invoices_due_date_valid",
            ),
            models.CheckConstraint(
                condition=Q(subtotal__gte=0),
                name="invoices_subtotal_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(discount__gte=0, discount__lte=F("subtotal")),
                name="invoices_discount_within_subtotal",
            ),
            models.CheckConstraint(
                condition=Q(total_amount=F("subtotal") - F("discount")),
                name="invoices_total_matches_subtotal",
            ),
            models.CheckConstraint(
                condition=Q(
                    amount_paid__gte=0,
                    amount_paid__lte=F("total_amount"),
                ),
                name="invoices_paid_amount_valid",
            ),
            models.CheckConstraint(
                condition=Q(balance_due=F("total_amount") - F("amount_paid")),
                name="invoices_balance_matches_amounts",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["DRAFT", "CANCELLED"]) | Q(total_amount__gt=0),
                name="invoices_issued_total_positive",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["DRAFT", "CANCELLED"]) | Q(balance_due__gte=0),
                name="invoices_issued_balance_nonnegative",
            ),
            models.CheckConstraint(
                condition=~Q(status="PAID") | Q(balance_due=0),
                name="invoices_paid_balance_zero",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status="PARTIALLY_PAID")
                    | Q(amount_paid__gt=0, balance_due__gt=0)
                ),
                name="invoices_partial_payment_valid",
            ),
            models.CheckConstraint(
                condition=~Q(status="ISSUED") | Q(amount_paid=0),
                name="invoices_issued_unpaid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "due_date"],
                name="invoices_school_status_due_idx",
            ),
            models.Index(
                fields=["school", "student", "-issue_date"],
                name="invoices_student_history_idx",
            ),
            models.Index(
                fields=["school", "parent", "-issue_date"],
                name="invoices_parent_history_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.term_id and self.academic_session_id:
            if self.term.academic_session_id != self.academic_session_id:
                raise ValidationError(
                    {"term": "The term must belong to the selected academic session."}
                )

    def __str__(self):
        return f"{self.invoice_number} - {self.student}"


class InvoiceItem(SchoolScopedModel):
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="items",
    )
    fee_category = models.ForeignKey(
        "fees.FeeCategory",
        on_delete=models.PROTECT,
        related_name="invoice_items",
    )
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField(default=1)
    unit_amount = models.DecimalField(max_digits=12, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["invoice_id", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="invoice_items_quantity_positive",
            ),
            models.CheckConstraint(
                condition=Q(unit_amount__gte=0),
                name="invoice_items_unit_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=Q(total_amount=F("unit_amount") * F("quantity")),
                name="invoice_items_total_matches_quantity",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "invoice"],
                name="invitem_school_inv_idx",
            ),
        ]

    def __str__(self):
        return f"{self.description} - {self.total_amount}"
