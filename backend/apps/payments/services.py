from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import SchoolMembership
from apps.accounts.services import require_school_roles
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.invoices.models import Invoice
from apps.payments.models import InvoicePaymentAllocation

CENT = Decimal("0.01")
PAYMENT_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.SCHOOL_ACCOUNTANT,
}


def _money(value):
    if isinstance(value, float):
        raise TypeError("Financial values must not use floating-point numbers.")
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


@transaction.atomic
def allocate_invoice_payment(
    *,
    invoice_id,
    school,
    amount,
    reference="",
    payment_method=InvoicePaymentAllocation.Method.OTHER,
    paid_at=None,
    actor=None,
    notes="",
):
    if actor is not None:
        require_school_roles(actor, school, PAYMENT_ROLES)
    amount = _money(amount)
    if amount <= 0:
        raise ValidationError({"amount": "Payment allocation must be positive."})

    invoice = Invoice.objects.select_for_update().for_school(school).get(pk=invoice_id)
    if invoice.status in {Invoice.Status.DRAFT, Invoice.Status.CANCELLED}:
        raise ValidationError(
            "Payments cannot be allocated to draft or cancelled invoices."
        )
    if amount > invoice.balance_due:
        raise ValidationError(
            {"amount": "Payment allocation exceeds the invoice balance."}
        )
    previous_balance = invoice.balance_due
    allocation = InvoicePaymentAllocation(
        school=school,
        invoice=invoice,
        amount=amount,
        reference=reference,
        notes=notes,
        payment_method=payment_method,
        paid_at=paid_at or timezone.now(),
        recorded_by=actor,
    )
    try:
        with transaction.atomic():
            allocation.full_clean()
            allocation.save()
    except IntegrityError as exc:
        raise ValidationError(
            {"reference": "This payment reference already exists in this school."}
        ) from exc
    invoice.refresh_from_db()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=invoice,
        previous_values={"balance_due": previous_balance},
        new_values={
            "amount_paid": invoice.amount_paid,
            "balance_due": invoice.balance_due,
            "allocation_id": str(allocation.pk),
        },
    )
    return allocation
