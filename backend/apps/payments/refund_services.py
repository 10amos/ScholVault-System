import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.ledger.services import (
    get_school_account,
    get_wallet_account,
    post_journal,
)
from apps.notifications.tasks import send_financial_notification
from apps.payments.models import Refund, WalletInvoicePayment
from apps.wallets.models import Wallet

RESERVING_STATUSES = [
    Refund.Status.PENDING_APPROVAL,
    Refund.Status.APPROVED,
    Refund.Status.PROCESSING,
    Refund.Status.SUCCESSFUL,
]


@transaction.atomic
def request_invoice_refund(
    *,
    original_payment,
    amount,
    reason,
    idempotency_key,
    requested_by,
):
    if isinstance(amount, float):
        raise TypeError("Financial values must not use floating-point numbers.")
    amount = Decimal(amount)
    if amount != amount.quantize(Decimal("0.01")):
        raise ValidationError({"amount": "Refund amount must have two decimal places."})
    amount = amount.quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValidationError({"amount": "Refund amount must be positive."})
    if not reason or len(reason) > 500:
        raise ValidationError({"reason": "Provide a reason of at most 500 characters."})
    if not 8 <= len(idempotency_key) <= 100:
        raise ValidationError(
            {"Idempotency-Key": "Use an idempotency key between 8 and 100 characters."}
        )

    wallet = (
        Wallet.objects.select_for_update()
        .select_related("school", "parent")
        .get(pk=original_payment.wallet_id)
    )
    payment = WalletInvoicePayment.objects.select_for_update().get(
        pk=original_payment.pk,
        school_id=wallet.school_id,
        wallet_id=wallet.pk,
    )
    if payment.parent.user_id != requested_by.pk:
        raise ValidationError("Only the wallet owner may request this refund.")
    existing = Refund.objects.filter(
        wallet=wallet,
        idempotency_key=idempotency_key,
    ).first()
    if existing is not None:
        if existing.original_payment_id != payment.pk or existing.amount != amount:
            raise ValidationError(
                {"Idempotency-Key": "This key was used for another refund request."}
            )
        return existing

    reserved = Refund.objects.filter(
        original_payment=payment,
        status__in=RESERVING_STATUSES,
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    if amount > payment.amount - reserved:
        raise ValidationError(
            {"amount": "Refund exceeds the remaining refundable amount."}
        )

    refund = Refund(
        school=payment.school,
        parent=payment.parent,
        wallet=wallet,
        original_payment=payment,
        invoice=payment.invoice,
        refund_reference=f"RF-{uuid.uuid4().hex.upper()}",
        idempotency_key=idempotency_key,
        amount=amount,
        currency=payment.currency,
        reason=reason,
        status=Refund.Status.PENDING_APPROVAL,
        requested_by=requested_by,
    )
    refund.full_clean()
    refund.save()
    record_audit_log(
        school=refund.school,
        user=requested_by,
        action=AuditLog.Action.CREATE,
        instance=refund,
        new_values={
            "refund_reference": refund.refund_reference,
            "original_payment_id": str(payment.pk),
            "amount": amount,
            "status": refund.status,
        },
    )
    return refund


@transaction.atomic
def approve_refund(*, refund_id, school, approved_by):
    refund = Refund.objects.select_for_update().get(pk=refund_id, school=school)
    if refund.status != Refund.Status.PENDING_APPROVAL:
        raise ValidationError("Only pending refund requests can be approved.")
    if refund.requested_by_id == approved_by.pk:
        raise ValidationError("A refund requester cannot approve their own request.")
    refund.status = Refund.Status.APPROVED
    refund.approved_by = approved_by
    refund.save(update_fields=["status", "approved_by", "updated_at"])
    record_audit_log(
        school=school,
        user=approved_by,
        action=AuditLog.Action.UPDATE,
        instance=refund,
        previous_values={"status": Refund.Status.PENDING_APPROVAL},
        new_values={"status": refund.status, "approved_by": str(approved_by.pk)},
    )
    return refund


@transaction.atomic
def reject_refund(*, refund_id, school, rejected_by, reason):
    refund = Refund.objects.select_for_update().get(pk=refund_id, school=school)
    if refund.status != Refund.Status.PENDING_APPROVAL:
        raise ValidationError("Only pending refund requests can be rejected.")
    refund.status = Refund.Status.REJECTED
    refund.failure_reason = reason[:255]
    refund.save(update_fields=["status", "failure_reason", "updated_at"])
    record_audit_log(
        school=school,
        user=rejected_by,
        action=AuditLog.Action.UPDATE,
        instance=refund,
        previous_values={"status": Refund.Status.PENDING_APPROVAL},
        new_values={"status": refund.status, "failure_reason": refund.failure_reason},
    )
    return refund


@transaction.atomic
def process_invoice_refund(*, refund_id, school, processed_by):
    refund = Refund.objects.select_for_update().get(pk=refund_id, school=school)
    if refund.status == Refund.Status.SUCCESSFUL:
        return refund
    if refund.status != Refund.Status.APPROVED:
        raise ValidationError("Only approved refunds can be processed.")
    if refund.original_payment_id is None:
        raise ValidationError(
            "Provider deposit refunds are unavailable until provider refund support "
            "and eligibility are verified."
        )

    wallet = (
        Wallet.objects.select_for_update()
        .select_related("school", "parent__user")
        .get(pk=refund.wallet_id)
    )
    if wallet.status != Wallet.Status.ACTIVE:
        raise ValidationError("Refund cannot be credited to an inactive wallet.")
    payment = WalletInvoicePayment.objects.select_for_update().get(
        pk=refund.original_payment_id
    )
    refund.status = Refund.Status.PROCESSING
    refund.save(update_fields=["status", "updated_at"])

    settlement_account = get_school_account(
        school=refund.school,
        kind=LedgerAccount.Kind.SCHOOL_SETTLEMENT_PAYABLE,
        currency=refund.currency,
    )
    wallet_account = get_wallet_account(wallet)
    journal = post_journal(
        school=refund.school,
        reference=refund.refund_reference,
        transaction_type=LedgerJournal.TransactionType.REFUND,
        amount=refund.amount,
        currency=refund.currency,
        description=f"Refund for invoice payment {payment.reference}",
        wallet=wallet,
        parent=refund.parent,
        actor=processed_by,
        entries=[
            {
                "account": settlement_account,
                "side": LedgerEntry.Side.DEBIT,
                "amount": refund.amount,
            },
            {
                "account": wallet_account,
                "side": LedgerEntry.Side.CREDIT,
                "amount": refund.amount,
            },
        ],
        metadata={
            "refund_reference": refund.refund_reference,
            "original_payment_reference": payment.reference,
        },
    )
    refund.journal = journal
    refund.status = Refund.Status.SUCCESSFUL
    refund.processed_at = timezone.now()
    refund.save(update_fields=["journal", "status", "processed_at", "updated_at"])
    record_audit_log(
        school=refund.school,
        user=processed_by,
        action=AuditLog.Action.UPDATE,
        instance=refund,
        previous_values={"status": Refund.Status.APPROVED},
        new_values={
            "status": refund.status,
            "journal_id": str(journal.pk),
            "amount": refund.amount,
        },
    )
    transaction.on_commit(
        lambda: send_financial_notification.delay(
            f"Invoice refund processed — {refund.school.name}",
            (
                f"A refund of {refund.currency} {refund.amount} for invoice "
                f"{refund.invoice.invoice_number} was credited to your wallet. "
                f"Reference: {refund.refund_reference}."
            ),
            [refund.parent.user.email],
        ),
        robust=True,
    )
    return refund
