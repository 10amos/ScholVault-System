from django.db import models
from django.db.models import Q

from apps.core.models import SchoolScopedModel


class InvoicePaymentAllocation(SchoolScopedModel):
    """Verified amounts allocated to an invoice; no gateway processing is performed."""

    invoice = models.ForeignKey(
        "invoices.Invoice",
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    reference = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="payments_allocation_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["school", "reference"],
                condition=~Q(reference=""),
                name="payments_unique_school_reference",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "invoice", "-created_at"],
                name="payments_invoice_history_idx",
            ),
        ]

    def __str__(self):
        return f"{self.invoice.invoice_number}: {self.amount}"
