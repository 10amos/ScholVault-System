import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import SchoolScopedModel


class InvoicePaymentAllocation(SchoolScopedModel):
    """Verified amounts allocated to an invoice; no gateway processing is performed."""

    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer"
        POS = "POS", "POS"
        WALLET = "WALLET", "ScholVault wallet"
        OTHER = "OTHER", "Other"

    invoice = models.ForeignKey(
        "invoices.Invoice",
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    wallet_transaction = models.OneToOneField(
        "ledger.LedgerJournal",
        on_delete=models.PROTECT,
        related_name="invoice_payment_allocation",
        null=True,
        blank=True,
    )
    payment_plan = models.ForeignKey(
        "collections.ParentPaymentPlan",
        on_delete=models.PROTECT,
        related_name="payment_allocations",
        null=True,
        blank=True,
    )
    instalment = models.ForeignKey(
        "collections.PaymentInstalment",
        on_delete=models.PROTECT,
        related_name="payment_allocations",
        null=True,
        blank=True,
    )
    reference = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.CharField(max_length=255, blank=True)
    payment_method = models.CharField(
        max_length=16,
        choices=Method.choices,
        default=Method.OTHER,
    )
    paid_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="recorded_invoice_payments",
        null=True,
        blank=True,
    )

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
            models.CheckConstraint(
                condition=(
                    Q(payment_method="WALLET", wallet_transaction__isnull=False)
                    | (~Q(payment_method="WALLET") & Q(wallet_transaction__isnull=True))
                ),
                name="payments_wallet_allocation_journal_ck",
            ),
            models.CheckConstraint(
                condition=(
                    Q(payment_plan__isnull=True, instalment__isnull=True)
                    | Q(payment_plan__isnull=False, instalment__isnull=False)
                ),
                name="payments_plan_allocation_pair_ck",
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

    def clean(self):
        super().clean()
        if self.wallet_transaction_id:
            journal = self.wallet_transaction
            if (
                self.payment_method != self.Method.WALLET
                or journal.school_id != self.school_id
                or journal.amount != self.amount
                or journal.reference != self.reference
                or journal.currency != "NGN"
                or journal.status != "POSTED"
                or journal.transaction_type != "FEE_PAYMENT"
                or journal.wallet_id is None
                or journal.parent_id != self.invoice.parent_id
                or journal.metadata.get("invoice_id") != str(self.invoice_id)
            ):
                raise ValidationError(
                    "A wallet allocation must reference its matching posted journal."
                )
        elif self.payment_method == self.Method.WALLET:
            raise ValidationError(
                {"wallet_transaction": "Wallet allocations require a posted journal."}
            )
        if bool(self.payment_plan_id) != bool(self.instalment_id):
            raise ValidationError("A payment plan and instalment must be set together.")
        if self.payment_plan_id:
            if (
                self.payment_plan.school_id != self.school_id
                or self.payment_plan.invoice_id != self.invoice_id
                or self.payment_plan.parent_id != self.invoice.parent_id
                or self.instalment.payment_plan_id != self.payment_plan_id
                or self.instalment.school_id != self.school_id
                or self.payment_method != self.Method.WALLET
                or self.wallet_transaction_id is None
            ):
                raise ValidationError(
                    "A planned allocation must match its wallet transaction and plan."
                )

    def save(self, *args, **kwargs):
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).first()
            if previous and (
                previous.wallet_transaction_id
                or previous.payment_plan_id
                or self.wallet_transaction_id
                or self.payment_plan_id
            ):
                raise ValidationError("Wallet-backed allocations are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.wallet_transaction_id or self.payment_plan_id:
            raise ValidationError("Wallet-backed allocations cannot be deleted.")
        return super().delete(*args, **kwargs)


class PaymentIntent(models.Model):
    class Provider(models.TextChoices):
        PAYSTACK = "PAYSTACK", "Paystack"
        FLUTTERWAVE = "FLUTTERWAVE", "Flutterwave"

    class Status(models.TextChoices):
        INITIALIZING = "INITIALIZING", "Initializing"
        PENDING = "PENDING", "Pending"
        SUCCESSFUL = "SUCCESSFUL", "Successful"
        FAILED = "FAILED", "Failed"
        ABANDONED = "ABANDONED", "Abandoned"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="payment_intents",
    )
    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="payment_intents",
    )
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="payment_intents",
    )
    provider = models.CharField(
        max_length=16,
        choices=Provider.choices,
        default=Provider.PAYSTACK,
    )
    reference = models.CharField(max_length=100, unique=True)
    idempotency_key = models.CharField(max_length=100)
    provider_reference = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.INITIALIZING,
        db_index=True,
    )
    checkout_url = models.URLField(max_length=500, blank=True)
    provider_response = models.JSONField(default=dict, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["wallet", "idempotency_key"],
                name="payments_intent_wallet_idem_uq",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="payments_intent_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(currency="NGN"),
                name="payments_intent_currency_ngn",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "-created_at"],
                name="payments_intent_scope_idx",
            ),
        ]

    def __str__(self):
        return f"{self.provider}:{self.reference} ({self.status})"

    def clean(self):
        super().clean()
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
            or self.wallet.currency != self.currency
        ):
            raise ValidationError("Payment intent must match its wallet.")


class PaymentWebhookEvent(models.Model):
    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "Received"
        PROCESSED = "PROCESSED", "Processed"
        REJECTED = "REJECTED", "Rejected"

    provider = models.CharField(
        max_length=16,
        choices=PaymentIntent.Provider.choices,
    )
    event_key = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=80, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    signature_valid = models.BooleanField(default=False)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.RECEIVED,
        db_index=True,
    )
    payload = models.JSONField(default=dict, blank=True)
    error = models.CharField(max_length=255, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        indexes = [
            models.Index(
                fields=["provider", "status", "-received_at"],
                name="payments_webhook_status_idx",
            ),
        ]

    def __str__(self):
        return f"{self.provider}:{self.event_type or self.event_key}"


class WalletInvoicePayment(SchoolScopedModel):
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="invoice_payments",
    )
    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="wallet_invoice_payments",
    )
    invoice = models.ForeignKey(
        "invoices.Invoice",
        on_delete=models.PROTECT,
        related_name="wallet_payments",
    )
    allocation = models.OneToOneField(
        InvoicePaymentAllocation,
        on_delete=models.PROTECT,
        related_name="wallet_invoice_payment",
    )
    journal = models.OneToOneField(
        "ledger.LedgerJournal",
        on_delete=models.PROTECT,
        related_name="wallet_invoice_payment",
    )
    initiated_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="wallet_invoice_payments",
        null=True,
        blank=True,
    )
    reference = models.CharField(max_length=100, unique=True)
    idempotency_key = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["wallet", "idempotency_key"],
                name="payments_wallet_invoice_idem_uq",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="payments_wallet_invoice_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(currency="NGN"),
                name="payments_wallet_invoice_currency_ngn",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "invoice", "-created_at"],
                name="payments_wallet_invoice_idx",
            ),
        ]

    def __str__(self):
        return f"{self.reference} ({self.amount} {self.currency})"

    def clean(self):
        super().clean()
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
            or self.wallet.currency != self.currency
        ):
            raise ValidationError("Wallet payment does not match its wallet.")
        if self.invoice_id and (
            self.invoice.school_id != self.school_id
            or self.invoice.parent_id != self.parent_id
        ):
            raise ValidationError("Wallet payment does not match its invoice.")
        if self.allocation_id and (
            self.allocation.school_id != self.school_id
            or self.allocation.invoice_id != self.invoice_id
            or self.allocation.amount != self.amount
            or self.allocation.payment_method != InvoicePaymentAllocation.Method.WALLET
            or self.allocation.wallet_transaction_id != self.journal_id
        ):
            raise ValidationError("Wallet payment does not match its allocation.")
        if self.journal_id and (
            self.journal.school_id != self.school_id
            or self.journal.wallet_id != self.wallet_id
            or self.journal.parent_id != self.parent_id
            or self.journal.amount != self.amount
            or self.journal.currency != self.currency
            or self.journal.transaction_type != "FEE_PAYMENT"
            or self.journal.status != "POSTED"
        ):
            raise ValidationError("Wallet payment does not match its posted journal.")

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError("Wallet invoice payment records are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Wallet invoice payment records cannot be deleted.")


class Refund(SchoolScopedModel):
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        PENDING_APPROVAL = "PENDING_APPROVAL", "Pending approval"
        APPROVED = "APPROVED", "Approved"
        PROCESSING = "PROCESSING", "Processing"
        SUCCESSFUL = "SUCCESSFUL", "Successful"
        FAILED = "FAILED", "Failed"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="refunds",
    )
    original_payment = models.ForeignKey(
        WalletInvoicePayment,
        on_delete=models.PROTECT,
        related_name="refunds",
        null=True,
        blank=True,
    )
    payment_intent = models.ForeignKey(
        "payments.PaymentIntent",
        on_delete=models.PROTECT,
        related_name="refunds",
        null=True,
        blank=True,
    )
    invoice = models.ForeignKey(
        "invoices.Invoice",
        on_delete=models.PROTECT,
        related_name="refunds",
        null=True,
        blank=True,
    )
    journal = models.OneToOneField(
        "ledger.LedgerJournal",
        on_delete=models.PROTECT,
        related_name="refund",
        null=True,
        blank=True,
    )
    refund_reference = models.CharField(max_length=100, unique=True)
    idempotency_key = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")
    reason = models.CharField(max_length=500)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PENDING_APPROVAL,
        db_index=True,
    )
    provider_reference = models.CharField(max_length=100, blank=True)
    requested_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="requested_refunds",
    )
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="approved_refunds",
        null=True,
        blank=True,
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-requested_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["wallet", "idempotency_key"],
                name="payments_refund_wallet_idem_uq",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="payments_refund_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(currency="NGN"),
                name="payments_refund_currency_ngn",
            ),
            models.CheckConstraint(
                condition=(
                    Q(original_payment__isnull=False, payment_intent__isnull=True)
                    | Q(original_payment__isnull=True, payment_intent__isnull=False)
                ),
                name="payments_refund_one_origin",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "-requested_at"],
                name="payments_refund_scope_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
            or self.wallet.currency != self.currency
        ):
            raise ValidationError("Refund does not match its wallet.")
        if self.original_payment_id:
            payment = self.original_payment
            if (
                payment.school_id != self.school_id
                or payment.parent_id != self.parent_id
                or payment.wallet_id != self.wallet_id
                or payment.invoice_id != self.invoice_id
            ):
                raise ValidationError("Refund does not match its original payment.")
        if self.payment_intent_id:
            intent = self.payment_intent
            if (
                intent.school_id != self.school_id
                or intent.parent_id != self.parent_id
                or intent.wallet_id != self.wallet_id
                or self.invoice_id is not None
            ):
                raise ValidationError("Refund does not match its payment intent.")


class ReconciliationRun(SchoolScopedModel):
    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    provider = models.CharField(
        max_length=16,
        choices=PaymentIntent.Provider.choices,
        default=PaymentIntent.Provider.PAYSTACK,
    )
    run_reference = models.CharField(max_length=100, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.RUNNING,
        db_index=True,
    )
    total_provider_transactions = models.PositiveIntegerField(default=0)
    total_internal_transactions = models.PositiveIntegerField(default=0)
    matched_transactions = models.PositiveIntegerField(default=0)
    unmatched_transactions = models.PositiveIntegerField(default=0)
    discrepancies = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    initiated_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="payment_reconciliation_runs",
    )

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")),
                name="payments_recon_date_range_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "-started_at"],
                name="payments_recon_scope_idx",
            ),
        ]


class ReconciliationItem(SchoolScopedModel):
    class MatchStatus(models.TextChoices):
        MATCHED = "MATCHED", "Matched"
        UNMATCHED_PROVIDER = "UNMATCHED_PROVIDER", "Unmatched provider"
        UNMATCHED_INTERNAL = "UNMATCHED_INTERNAL", "Unmatched internal"
        DISCREPANCY = "DISCREPANCY", "Discrepancy"
        DUPLICATE = "DUPLICATE", "Duplicate"

    class ResolutionStatus(models.TextChoices):
        OPEN = "OPEN", "Open"
        RESOLVED = "RESOLVED", "Resolved"
        IGNORED = "IGNORED", "Ignored"

    reconciliation_run = models.ForeignKey(
        ReconciliationRun,
        on_delete=models.PROTECT,
        related_name="items",
    )
    provider_reference = models.CharField(max_length=100, blank=True)
    provider_transaction_id = models.CharField(max_length=100, blank=True)
    internal_reference = models.CharField(max_length=100, blank=True)
    provider_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    internal_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    currency = models.CharField(max_length=3, blank=True)
    provider_status = models.CharField(max_length=24, blank=True)
    internal_status = models.CharField(max_length=24, blank=True)
    match_status = models.CharField(
        max_length=24,
        choices=MatchStatus.choices,
        db_index=True,
    )
    discrepancy_reason = models.TextField(blank=True)
    resolution_status = models.CharField(
        max_length=12,
        choices=ResolutionStatus.choices,
        default=ResolutionStatus.OPEN,
        db_index=True,
    )
    resolution_note = models.CharField(max_length=500, blank=True)
    resolved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="resolved_payment_reconciliation_items",
        null=True,
        blank=True,
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["match_status", "provider_reference", "internal_reference"]
        indexes = [
            models.Index(
                fields=["school", "resolution_status", "match_status"],
                name="payments_recon_item_scope_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.reconciliation_run_id and (
            self.reconciliation_run.school_id != self.school_id
        ):
            raise ValidationError("Reconciliation item must match its run's school.")
