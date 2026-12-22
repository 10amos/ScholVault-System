import uuid
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.collections.exceptions import CollectionFailure
from apps.collections.models import (
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)
from apps.invoices.models import Invoice
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.ledger.services import (
    get_school_account,
    get_wallet_account,
    get_wallet_balance,
    post_journal,
)
from apps.notifications.tasks import send_financial_notification
from apps.payments.models import (
    InvoicePaymentAllocation,
    WalletInvoicePayment,
)
from apps.schools.models import SchoolSettings
from apps.wallets.models import Wallet

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def _money(amount):
    if isinstance(amount, float):
        raise TypeError("Financial values must not use floating-point numbers.")
    value = Decimal(amount)
    if value != value.quantize(CENT):
        raise ValidationError(
            {"amount": "Amount must have at most two decimal places."}
        )
    return value.quantize(CENT)


def _validate_collection_context(
    *,
    wallet,
    invoice,
    amount,
    payment_plan_id,
    instalment_id,
):
    if not payment_plan_id or not instalment_id:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "An automated collection requires a payment plan and instalment.",
        )
    try:
        plan = (
            ParentPaymentPlan.objects.select_for_update(of=("self",))
            .select_related("collection_policy")
            .get(
                pk=payment_plan_id,
                school_id=invoice.school_id,
                parent_id=invoice.parent_id,
                invoice_id=invoice.pk,
            )
        )
        instalment = PaymentInstalment.objects.select_for_update(of=("self",)).get(
            pk=instalment_id,
            school_id=invoice.school_id,
            payment_plan=plan,
        )
    except (ParentPaymentPlan.DoesNotExist, PaymentInstalment.DoesNotExist) as exc:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The payment plan or instalment is not available for this invoice.",
        ) from exc

    if (
        plan.student_id != invoice.student_id
        or plan.currency != wallet.currency
        or plan.collection_policy.status != FeeCollectionPolicy.Status.ACTIVE
        or instalment.status == PaymentInstalment.Status.CANCELLED
        or instalment.status == PaymentInstalment.Status.PAID
    ):
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The payment plan or instalment is not eligible for collection.",
        )

    timezone_name = (
        SchoolSettings.objects.filter(school_id=invoice.school_id)
        .values_list("timezone", flat=True)
        .first()
        or "Africa/Lagos"
    )
    try:
        school_timezone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise CollectionFailure(
            CollectionAttemptFailure.SYSTEM_ERROR,
            "The school's configured timezone is invalid.",
        ) from exc
    local_today = timezone.localdate(timezone=school_timezone)

    authorization = (
        PaymentAuthorization.objects.select_for_update(of=("self",))
        .filter(
            school_id=invoice.school_id,
            parent_id=invoice.parent_id,
            wallet=wallet,
            payment_plan=plan,
        )
        .order_by("-authorization_date")
        .first()
    )
    if (
        authorization is None
        or authorization.authorization_status != PaymentAuthorization.Status.AUTHORIZED
        or authorization.withdrawn_at is not None
        or authorization.expiry_date < local_today
        or authorization.currency != wallet.currency
        or authorization.authorized_amount < plan.total_amount
        or authorization.collection_frequency != plan.frequency
    ):
        raise CollectionFailure(
            CollectionAttemptFailure.AUTHORIZATION_WITHDRAWN,
            "A current parent authorization is required for collection.",
        )
    if plan.status != ParentPaymentPlan.Status.ACTIVE:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The payment plan is not active.",
        )

    if (
        instalment.due_date > local_today
        or instalment.due_date < plan.collection_policy.collection_start_date
        or instalment.due_date > plan.collection_policy.collection_due_date
    ):
        raise CollectionFailure(
            CollectionAttemptFailure.COLLECTION_NOT_DUE,
            "The scheduled collection date has not arrived.",
        )
    if invoice.status == Invoice.Status.CANCELLED:
        raise CollectionFailure(
            CollectionAttemptFailure.INVOICE_CANCELLED,
            "The invoice has been cancelled.",
        )
    if invoice.balance_due <= ZERO:
        raise CollectionFailure(
            CollectionAttemptFailure.INVOICE_ALREADY_PAID,
            "The invoice has no remaining balance.",
        )
    if invoice.status not in {
        Invoice.Status.ISSUED,
        Invoice.Status.PARTIALLY_PAID,
        Invoice.Status.OVERDUE,
    }:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The invoice is not eligible for collection.",
        )
    plan_paid = (
        InvoicePaymentAllocation.objects.filter(payment_plan=plan).aggregate(
            total=Sum("amount")
        )["total"]
        or ZERO
    )
    plan_outstanding = plan.total_amount - plan_paid
    if (
        plan_outstanding != plan.outstanding_amount
        or invoice.balance_due < plan_outstanding
        or instalment.amount_paid > instalment.amount_due
    ):
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The invoice balance or payment plan changed. Review and reauthorize "
            "a plan for the current balance.",
        )

    instalment_paid = (
        InvoicePaymentAllocation.objects.filter(instalment=instalment).aggregate(
            total=Sum("amount")
        )["total"]
        or ZERO
    )
    instalment_remaining = instalment.amount_due - instalment_paid
    if instalment_remaining <= ZERO:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The scheduled instalment has already been paid.",
        )
    collection_amount = min(amount, instalment_remaining)
    if collection_amount > invoice.balance_due:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The scheduled instalment exceeds the invoice balance.",
        )
    if collection_amount < instalment_remaining and not (
        plan.collection_policy.allow_partial_collection
    ):
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "Partial collection is not enabled for this policy.",
        )
    return plan, instalment, authorization, collection_amount


class CollectionAttemptFailure:
    INVALID_PAYMENT_PLAN = "INVALID_PAYMENT_PLAN"
    AUTHORIZATION_WITHDRAWN = "AUTHORIZATION_WITHDRAWN"
    COLLECTION_NOT_DUE = "COLLECTION_NOT_DUE"
    INVOICE_CANCELLED = "INVOICE_CANCELLED"
    INVOICE_ALREADY_PAID = "INVOICE_ALREADY_PAID"
    SYSTEM_ERROR = "SYSTEM_ERROR"
    WALLET_SUSPENDED = "WALLET_SUSPENDED"
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"


@transaction.atomic
def pay_invoice_from_wallet(
    *,
    wallet,
    invoice,
    amount,
    idempotency_key,
    initiated_by,
    payment_plan_id=None,
    instalment_id=None,
):
    amount = _money(amount)
    is_automated_collection = payment_plan_id is not None or instalment_id is not None
    if is_automated_collection and not (payment_plan_id and instalment_id):
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "An automated collection requires both a payment plan and instalment.",
        )
    if not is_automated_collection and initiated_by is None:
        raise PermissionDenied("A parent must initiate manual wallet payments.")
    if amount <= 0:
        raise ValidationError({"amount": "Payment amount must be positive."})
    if not idempotency_key or not 8 <= len(idempotency_key) <= 100:
        raise ValidationError(
            {"Idempotency-Key": "Use an idempotency key between 8 and 100 characters."}
        )

    wallet = (
        Wallet.objects.select_for_update(of=("self",))
        .select_related("school", "parent__user")
        .get(pk=wallet.pk)
    )
    if initiated_by is not None and wallet.parent.user_id != initiated_by.pk:
        raise PermissionDenied("You cannot use another parent's wallet.")

    existing = WalletInvoicePayment.objects.filter(
        wallet=wallet,
        idempotency_key=idempotency_key,
    ).first()
    if existing is not None:
        if existing.invoice_id != invoice.pk or existing.amount != amount:
            raise ValidationError(
                {"Idempotency-Key": "This key was already used for another payment."}
            )
        return existing

    try:
        invoice = (
            Invoice.objects.select_for_update(of=("self",))
            .select_related("school", "parent")
            .get(pk=invoice.pk, school_id=wallet.school_id)
        )
    except Invoice.DoesNotExist as exc:
        raise ValidationError(
            "Invoice and wallet must belong to the same school."
        ) from exc

    if invoice.parent_id != wallet.parent_id:
        raise PermissionDenied("You cannot pay an invoice assigned to another parent.")
    if is_automated_collection:
        if invoice.status == Invoice.Status.CANCELLED:
            raise CollectionFailure(
                CollectionAttemptFailure.INVOICE_CANCELLED,
                "The invoice has been cancelled.",
            )
        if invoice.balance_due <= ZERO:
            raise CollectionFailure(
                CollectionAttemptFailure.INVOICE_ALREADY_PAID,
                "The invoice has no remaining balance.",
            )
    elif invoice.status not in {
        Invoice.Status.ISSUED,
        Invoice.Status.PARTIALLY_PAID,
        Invoice.Status.OVERDUE,
    }:
        raise ValidationError("This invoice is not eligible for payment.")
    if amount > invoice.balance_due:
        if not is_automated_collection:
            raise ValidationError({"amount": "Payment exceeds the invoice balance."})
    if wallet.status != Wallet.Status.ACTIVE:
        if is_automated_collection:
            raise CollectionFailure(
                CollectionAttemptFailure.WALLET_SUSPENDED,
                "The wallet is not active.",
            )
        raise ValidationError("This wallet is not active.")
    plan = instalment = authorization = None
    if is_automated_collection:
        plan, instalment, authorization, amount = _validate_collection_context(
            wallet=wallet,
            invoice=invoice,
            amount=amount,
            payment_plan_id=payment_plan_id,
            instalment_id=instalment_id,
        )
    available_balance = get_wallet_balance(wallet)
    if amount > available_balance:
        if (
            is_automated_collection
            and plan.collection_policy.allow_partial_collection
            and available_balance > ZERO
        ):
            amount = available_balance.quantize(CENT)
        elif is_automated_collection:
            raise CollectionFailure(
                CollectionAttemptFailure.INSUFFICIENT_FUNDS,
                "Insufficient available wallet balance.",
            )
        else:
            raise ValidationError({"amount": "Insufficient available wallet balance."})
    if amount > invoice.balance_due:
        raise CollectionFailure(
            CollectionAttemptFailure.INVALID_PAYMENT_PLAN,
            "The collection amount exceeds the invoice balance.",
        )

    reference = f"WIP-{uuid.uuid4().hex.upper()}"
    wallet_account = get_wallet_account(wallet)
    settlement_account = get_school_account(
        school=invoice.school,
        kind=LedgerAccount.Kind.SCHOOL_SETTLEMENT_PAYABLE,
        currency=wallet.currency,
    )
    journal = post_journal(
        school=invoice.school,
        reference=reference,
        transaction_type=LedgerJournal.TransactionType.FEE_PAYMENT,
        amount=amount,
        currency=wallet.currency,
        description=f"Wallet payment for invoice {invoice.invoice_number}",
        wallet=wallet,
        parent=wallet.parent,
        actor=initiated_by,
        entries=[
            {
                "account": wallet_account,
                "side": LedgerEntry.Side.DEBIT,
                "amount": amount,
            },
            {
                "account": settlement_account,
                "side": LedgerEntry.Side.CREDIT,
                "amount": amount,
            },
        ],
        metadata={"invoice_id": str(invoice.pk)},
    )
    allocation = InvoicePaymentAllocation(
        school=invoice.school,
        invoice=invoice,
        wallet_transaction=journal,
        payment_plan=plan,
        instalment=instalment,
        reference=reference,
        amount=amount,
        notes=(
            "Scheduled payment-plan collection."
            if is_automated_collection
            else "Paid from the ScholVault parent wallet."
        ),
        payment_method=InvoicePaymentAllocation.Method.WALLET,
        paid_at=timezone.now(),
        recorded_by=initiated_by,
    )
    allocation.full_clean()
    try:
        with transaction.atomic():
            allocation.save()
    except IntegrityError as exc:
        raise ValidationError(
            {"reference": "This invoice payment reference already exists."}
        ) from exc

    invoice.refresh_from_db()
    payment = WalletInvoicePayment(
        school=invoice.school,
        wallet=wallet,
        parent=wallet.parent,
        invoice=invoice,
        allocation=allocation,
        journal=journal,
        initiated_by=initiated_by,
        reference=reference,
        idempotency_key=idempotency_key,
        amount=amount,
        currency=wallet.currency,
    )
    payment.full_clean()
    payment.save()
    if is_automated_collection:
        instalment_paid = (
            InvoicePaymentAllocation.objects.filter(instalment=instalment).aggregate(
                total=Sum("amount")
            )["total"]
            or ZERO
        )
        instalment.amount_paid = instalment_paid
        if instalment_paid >= instalment.amount_due:
            instalment.status = PaymentInstalment.Status.PAID
            instalment.paid_at = timezone.now()
        else:
            instalment.status = PaymentInstalment.Status.PARTIALLY_PAID
        instalment.save(
            update_fields=["amount_paid", "status", "paid_at", "updated_at"]
        )

        plan_paid = (
            InvoicePaymentAllocation.objects.filter(payment_plan=plan).aggregate(
                total=Sum("amount")
            )["total"]
            or ZERO
        )
        plan.amount_paid = plan_paid
        plan.outstanding_amount = plan.total_amount - plan_paid
        plan.next_collection_date = (
            plan.instalments.exclude(
                status__in=[
                    PaymentInstalment.Status.PAID,
                    PaymentInstalment.Status.CANCELLED,
                ]
            )
            .order_by("due_date")
            .values_list("due_date", flat=True)
            .first()
        )
        if plan.outstanding_amount == ZERO:
            plan.status = ParentPaymentPlan.Status.COMPLETED
        plan.save(
            update_fields=[
                "amount_paid",
                "outstanding_amount",
                "next_collection_date",
                "status",
                "updated_at",
            ]
        )
    record_audit_log(
        school=invoice.school,
        user=initiated_by,
        action=AuditLog.Action.CREATE,
        instance=allocation,
        new_values={
            "reference": reference,
            "invoice_id": str(invoice.pk),
            "wallet_id": str(wallet.pk),
            "amount": amount,
            "payment_method": InvoicePaymentAllocation.Method.WALLET,
            "payment_plan_id": str(plan.pk) if plan else None,
            "instalment_id": str(instalment.pk) if instalment else None,
        },
    )
    record_audit_log(
        school=invoice.school,
        user=initiated_by,
        action=AuditLog.Action.UPDATE,
        instance=invoice,
        previous_values={"balance_due": invoice.balance_due + amount},
        new_values={
            "amount_paid": invoice.amount_paid,
            "balance_due": invoice.balance_due,
            "wallet_payment_id": str(payment.pk),
        },
    )
    transaction.on_commit(
        lambda: send_financial_notification.delay(
            f"Invoice payment received — {invoice.school.name}",
            (
                f"A wallet payment of {wallet.currency} {amount} was applied to "
                f"invoice {invoice.invoice_number}. Reference: {reference}."
            ),
            [
                wallet.parent.user.email,
                *([invoice.school.email] if invoice.school.email else []),
            ],
        ),
        robust=True,
    )
    return payment
