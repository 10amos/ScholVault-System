from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import SchoolScopedModel


class FeeCollectionPolicy(SchoolScopedModel):
    class Frequency(models.TextChoices):
        ONE_TIME = "ONE_TIME", "One time"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        TERMLY = "TERMLY", "Termly"
        CUSTOM = "CUSTOM", "Custom"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SCHEDULED = "SCHEDULED", "Scheduled"
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    name = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    academic_session = models.ForeignKey(
        "academics.AcademicSession",
        on_delete=models.PROTECT,
        related_name="fee_collection_policies",
    )
    term = models.ForeignKey(
        "academics.Term",
        on_delete=models.PROTECT,
        related_name="fee_collection_policies",
    )
    fee_category = models.ForeignKey(
        "fees.FeeCategory",
        on_delete=models.PROTECT,
        related_name="collection_policies",
    )
    applicable_classes = models.ManyToManyField(
        "academics.Class",
        blank=True,
        related_name="fee_collection_policies",
    )
    collection_start_date = models.DateField()
    collection_due_date = models.DateField()
    first_collection_date = models.DateField()
    collection_frequency = models.CharField(
        max_length=12,
        choices=Frequency.choices,
    )
    allow_partial_collection = models.BooleanField(default=False)
    allow_installments = models.BooleanField(default=True)
    maximum_retry_attempts = models.PositiveSmallIntegerField(default=3)
    retry_interval_days = models.PositiveSmallIntegerField(default=3)
    notification_enabled = models.BooleanField(default=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="created_fee_collection_policies",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="collections_policy_school_name_uq",
            ),
            models.CheckConstraint(
                condition=Q(collection_due_date__gte=models.F("collection_start_date")),
                name="collections_policy_date_order_ck",
            ),
            models.CheckConstraint(
                condition=Q(maximum_retry_attempts__lte=10),
                name="collections_policy_retry_limit_ck",
            ),
            models.CheckConstraint(
                condition=Q(retry_interval_days__lte=90),
                name="collections_policy_retry_interval_ck",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "first_collection_date"],
                name="collections_policy_due_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if not (
            self.academic_session_id
            and self.term_id
            and self.collection_start_date
            and self.collection_due_date
            and self.first_collection_date
        ):
            return
        if self.term.academic_session_id != self.academic_session_id:
            raise ValidationError(
                {"term": "The term must belong to the selected academic session."}
            )
        if not (
            self.collection_start_date
            <= self.first_collection_date
            <= self.collection_due_date
        ):
            raise ValidationError(
                {
                    "first_collection_date": (
                        "The first collection date must fall within the collection "
                        "window."
                    )
                }
            )
        if (
            self.collection_start_date < self.term.start_date
            or self.collection_due_date > self.term.end_date
        ):
            raise ValidationError(
                "The collection window must fall within the selected term."
            )
        if self.maximum_retry_attempts and not self.retry_interval_days:
            raise ValidationError(
                {
                    "retry_interval_days": (
                        "A positive retry interval is required when retries "
                        "are enabled."
                    )
                }
            )


class ParentPaymentPlan(SchoolScopedModel):
    class Frequency(models.TextChoices):
        ONE_TIME = "ONE_TIME", "Full payment"
        WEEKLY = "WEEKLY", "Weekly instalments"
        MONTHLY = "MONTHLY", "Monthly instalments"
        TERMLY = "TERMLY", "Termly instalments"
        CUSTOM = "CUSTOM", "Custom instalments"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending authorization"
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        DEFAULTED = "DEFAULTED", "Defaulted"

    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="payment_plans",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="payment_plans",
    )
    invoice = models.ForeignKey(
        "invoices.Invoice",
        on_delete=models.PROTECT,
        related_name="payment_plans",
    )
    collection_policy = models.ForeignKey(
        FeeCollectionPolicy,
        on_delete=models.PROTECT,
        related_name="payment_plans",
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    outstanding_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")
    instalment_count = models.PositiveSmallIntegerField()
    frequency = models.CharField(max_length=12, choices=Frequency.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    next_collection_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="created_parent_payment_plans",
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(total_amount__gt=0)
                    & Q(amount_paid__gte=0)
                    & Q(amount_paid__lte=models.F("total_amount"))
                    & Q(
                        outstanding_amount=(
                            models.F("total_amount") - models.F("amount_paid")
                        )
                    )
                ),
                name="collections_plan_amounts_valid",
            ),
            models.CheckConstraint(
                condition=Q(currency="NGN"),
                name="collections_plan_currency_ngn",
            ),
            models.CheckConstraint(
                condition=Q(instalment_count__gte=1, instalment_count__lte=24),
                name="collections_plan_instalment_count_ck",
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=models.F("start_date")),
                name="collections_plan_date_order_ck",
            ),
            models.UniqueConstraint(
                fields=["school", "invoice"],
                condition=Q(status__in=["PENDING", "ACTIVE", "PAUSED"]),
                name="collections_one_open_plan_invoice_uq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "parent", "status", "-created_at"],
                name="collections_plan_parent_idx",
            ),
            models.Index(
                fields=["school", "status", "next_collection_date"],
                name="collections_plan_due_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.invoice_id and (
            self.invoice.parent_id != self.parent_id
            or self.invoice.student_id != self.student_id
        ):
            raise ValidationError("The plan parent and student must match the invoice.")
        if self.collection_policy_id and self.invoice_id:
            policy = self.collection_policy
            if (
                policy.academic_session_id != self.invoice.academic_session_id
                or policy.term_id != self.invoice.term_id
            ):
                raise ValidationError(
                    "The collection policy must match the invoice period."
                )


class PaymentInstalment(SchoolScopedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially paid"
        PAID = "PAID", "Paid"
        OVERDUE = "OVERDUE", "Overdue"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    payment_plan = models.ForeignKey(
        ParentPaymentPlan,
        on_delete=models.PROTECT,
        related_name="instalments",
    )
    instalment_number = models.PositiveSmallIntegerField()
    amount_due = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    due_date = models.DateField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["payment_plan_id", "instalment_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["payment_plan", "instalment_number"],
                name="collections_instalment_plan_number_uq",
            ),
            models.CheckConstraint(
                condition=Q(
                    instalment_number__gte=1,
                    amount_due__gt=0,
                    amount_paid__gte=0,
                    amount_paid__lte=models.F("amount_due"),
                ),
                name="collections_instalment_amounts_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "due_date"],
                name="collections_instalment_due_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.payment_plan_id and self.payment_plan.school_id != self.school_id:
            raise ValidationError("The instalment must match its plan's school.")


class PaymentAuthorization(SchoolScopedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        AUTHORIZED = "AUTHORIZED", "Authorized"
        EXPIRED = "EXPIRED", "Expired"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"
        SUSPENDED = "SUSPENDED", "Suspended"

    class Method(models.TextChoices):
        IN_APP = "IN_APP", "Parent portal"

    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="payment_authorizations",
    )
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="payment_authorizations",
    )
    payment_plan = models.ForeignKey(
        ParentPaymentPlan,
        on_delete=models.PROTECT,
        related_name="authorizations",
    )
    authorization_reference = models.CharField(max_length=100, unique=True)
    authorization_status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    authorized_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")
    collection_frequency = models.CharField(
        max_length=12,
        choices=ParentPaymentPlan.Frequency.choices,
    )
    authorization_date = models.DateTimeField(default=timezone.now)
    expiry_date = models.DateField()
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    authorization_method = models.CharField(
        max_length=12,
        choices=Method.choices,
        default=Method.IN_APP,
    )
    terms_version = models.CharField(max_length=64)
    consent_record = models.JSONField(default=dict)

    class Meta:
        ordering = ["-authorization_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(authorized_amount__gt=0),
                name="collections_auth_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(currency="NGN"),
                name="collections_auth_currency_ngn",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        authorization_status="WITHDRAWN",
                        withdrawn_at__isnull=False,
                    )
                    | (
                        ~Q(authorization_status="WITHDRAWN")
                        & Q(withdrawn_at__isnull=True)
                    )
                ),
                name="collections_auth_withdrawn_at_valid",
            ),
            models.UniqueConstraint(
                fields=["school", "payment_plan"],
                condition=Q(
                    authorization_status__in=[
                        "PENDING",
                        "AUTHORIZED",
                        "SUSPENDED",
                    ]
                ),
                name="collections_one_live_auth_per_plan_uq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "parent", "authorization_status"],
                name="collections_auth_parent_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.payment_plan_id and (
            self.payment_plan.school_id != self.school_id
            or self.payment_plan.parent_id != self.parent_id
            or self.payment_plan.frequency != self.collection_frequency
        ):
            raise ValidationError("Authorization must match its payment plan.")
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
            or self.wallet.currency != self.currency
        ):
            raise ValidationError("Authorization must match its wallet.")

    def save(self, *args, **kwargs):
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).first()
            if previous:
                immutable_fields = (
                    "school_id",
                    "parent_id",
                    "wallet_id",
                    "payment_plan_id",
                    "authorization_reference",
                    "authorized_amount",
                    "currency",
                    "collection_frequency",
                    "authorization_date",
                    "expiry_date",
                    "authorization_method",
                    "terms_version",
                    "consent_record",
                )
                if any(
                    getattr(previous, field) != getattr(self, field)
                    for field in immutable_fields
                ):
                    raise ValidationError(
                        "Authorization terms and consent records are immutable."
                    )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Payment authorizations are retained as history.")


class CollectionAttempt(SchoolScopedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        SUCCESSFUL = "SUCCESSFUL", "Successful"
        FAILED = "FAILED", "Failed"
        SKIPPED = "SKIPPED", "Skipped"
        CANCELLED = "CANCELLED", "Cancelled"

    class FailureReason(models.TextChoices):
        INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS", "Insufficient funds"
        WALLET_SUSPENDED = "WALLET_SUSPENDED", "Wallet is not active"
        AUTHORIZATION_WITHDRAWN = (
            "AUTHORIZATION_WITHDRAWN",
            "Payment authorization is not active",
        )
        INVOICE_CANCELLED = "INVOICE_CANCELLED", "Invoice cancelled"
        INVOICE_ALREADY_PAID = "INVOICE_ALREADY_PAID", "Invoice already paid"
        INVALID_PAYMENT_PLAN = "INVALID_PAYMENT_PLAN", "Invalid payment plan"
        COLLECTION_NOT_DUE = "COLLECTION_NOT_DUE", "Collection is not due"
        SYSTEM_ERROR = "SYSTEM_ERROR", "System error"

    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="collection_attempts",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="collection_attempts",
    )
    invoice = models.ForeignKey(
        "invoices.Invoice",
        on_delete=models.PROTECT,
        related_name="collection_attempts",
    )
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="collection_attempts",
    )
    payment_plan = models.ForeignKey(
        ParentPaymentPlan,
        on_delete=models.PROTECT,
        related_name="collection_attempts",
    )
    instalment = models.ForeignKey(
        PaymentInstalment,
        on_delete=models.PROTECT,
        related_name="collection_attempts",
    )
    wallet_payment = models.OneToOneField(
        "payments.WalletInvoicePayment",
        on_delete=models.PROTECT,
        related_name="collection_attempt",
        null=True,
        blank=True,
    )
    attempt_reference = models.CharField(max_length=100, unique=True)
    idempotency_key = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    failure_reason = models.CharField(
        max_length=32,
        choices=FailureReason.choices,
        blank=True,
    )
    attempt_number = models.PositiveSmallIntegerField()
    scheduled_for = models.DateTimeField()
    attempted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "idempotency_key"],
                name="collections_attempt_school_idem_uq",
            ),
            models.UniqueConstraint(
                fields=["payment_plan", "instalment", "attempt_number"],
                name="collections_attempt_plan_instalment_num_uq",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="collections_attempt_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(attempt_number__gte=1),
                name="collections_attempt_number_positive",
            ),
            models.CheckConstraint(
                condition=Q(currency="NGN"),
                name="collections_attempt_currency_ngn",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(status="FAILED") & ~Q(failure_reason=""))
                    | (~Q(status="FAILED") & Q(failure_reason=""))
                ),
                name="collections_attempt_failure_reason_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="SUCCESSFUL", wallet_payment__isnull=False)
                    | (~Q(status="SUCCESSFUL") & Q(wallet_payment__isnull=True))
                ),
                name="collections_attempt_payment_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "scheduled_for"],
                name="collections_attempt_due_idx",
            ),
            models.Index(
                fields=["school", "payment_plan", "created_at"],
                name="collections_attempt_plan_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.payment_plan_id and (
            self.payment_plan.school_id != self.school_id
            or self.payment_plan.parent_id != self.parent_id
            or self.payment_plan.student_id != self.student_id
            or self.payment_plan.invoice_id != self.invoice_id
        ):
            raise ValidationError("Attempt parties must match the payment plan.")
        if self.instalment_id and (
            self.instalment.school_id != self.school_id
            or self.instalment.payment_plan_id != self.payment_plan_id
        ):
            raise ValidationError("Attempt instalment must match its payment plan.")
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
        ):
            raise ValidationError("Attempt wallet must match its parent and school.")
        if self.invoice_id and (
            self.invoice.school_id != self.school_id
            or self.invoice.parent_id != self.parent_id
            or self.invoice.student_id != self.student_id
        ):
            raise ValidationError("Attempt invoice must match its parties.")
        if self.wallet_payment_id and (
            self.wallet_payment.school_id != self.school_id
            or self.wallet_payment.parent_id != self.parent_id
            or self.wallet_payment.invoice_id != self.invoice_id
            or self.wallet_payment.wallet_id != self.wallet_id
            or self.wallet_payment.amount > self.amount
        ):
            raise ValidationError("Attempt result must match its wallet payment.")

    def save(self, *args, **kwargs):
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).first()
            if previous:
                immutable_fields = (
                    "school_id",
                    "parent_id",
                    "student_id",
                    "invoice_id",
                    "wallet_id",
                    "payment_plan_id",
                    "instalment_id",
                    "attempt_reference",
                    "idempotency_key",
                    "amount",
                    "currency",
                    "attempt_number",
                    "scheduled_for",
                )
                if any(
                    getattr(previous, field) != getattr(self, field)
                    for field in immutable_fields
                ):
                    raise ValidationError("Collection attempt details are immutable.")
                allowed_transitions = {
                    self.Status.PENDING: {
                        self.Status.PROCESSING,
                        self.Status.FAILED,
                        self.Status.CANCELLED,
                    },
                    self.Status.PROCESSING: {
                        self.Status.SUCCESSFUL,
                        self.Status.FAILED,
                        self.Status.SKIPPED,
                    },
                }
                if (
                    self.status != previous.status
                    and self.status
                    not in allowed_transitions.get(previous.status, set())
                ):
                    raise ValidationError("Invalid collection attempt status change.")
                if (
                    self.status == self.Status.SUCCESSFUL
                    and self.wallet_payment_id is None
                ):
                    raise ValidationError(
                        "Successful attempts require a wallet payment."
                    )
                if self.status == self.Status.FAILED and not self.failure_reason:
                    raise ValidationError("Failed attempts require a failure reason.")
                if self.status != self.Status.FAILED and self.failure_reason:
                    raise ValidationError(
                        "Only failed attempts may have a failure reason."
                    )
                if previous.status in {
                    self.Status.SUCCESSFUL,
                    self.Status.FAILED,
                    self.Status.SKIPPED,
                    self.Status.CANCELLED,
                }:
                    terminal_fields = (
                        "parent_id",
                        "student_id",
                        "invoice_id",
                        "wallet_id",
                        "payment_plan_id",
                        "instalment_id",
                        "wallet_payment_id",
                        "attempt_reference",
                        "idempotency_key",
                        "amount",
                        "currency",
                        "status",
                        "failure_reason",
                        "attempt_number",
                        "scheduled_for",
                        "attempted_at",
                        "completed_at",
                    )
                    if any(
                        getattr(previous, field) != getattr(self, field)
                        for field in terminal_fields
                    ):
                        raise ValidationError(
                            "Completed collection attempts are immutable."
                        )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Collection attempt history cannot be deleted.")


class CollectionNotification(SchoolScopedModel):
    class Type(models.TextChoices):
        UPCOMING_COLLECTION = "UPCOMING_COLLECTION", "Upcoming collection"

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        PROCESSING = "PROCESSING", "Processing"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"

    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="collection_notifications",
    )
    payment_plan = models.ForeignKey(
        ParentPaymentPlan,
        on_delete=models.PROTECT,
        related_name="collection_notifications",
    )
    instalment = models.ForeignKey(
        PaymentInstalment,
        on_delete=models.PROTECT,
        related_name="collection_notifications",
    )
    notification_type = models.CharField(max_length=32, choices=Type.choices)
    deduplication_key = models.CharField(max_length=120)
    recipient_email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
    )
    attempt_count = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)
    last_attempted_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "deduplication_key"],
                name="collections_notification_school_key_uq",
            ),
            models.CheckConstraint(
                condition=Q(attempt_count__lte=4),
                name="collections_notification_attempt_limit_ck",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="SENT", delivered_at__isnull=False)
                    | (
                        ~Q(status="SENT")
                        & Q(delivered_at__isnull=True)
                    )
                ),
                name="collections_notification_delivered_at_ck",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "created_at"],
                name="col_notif_status_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.payment_plan_id and (
            self.payment_plan.school_id != self.school_id
            or self.payment_plan.parent_id != self.parent_id
        ):
            raise ValidationError("Notification recipients must match the plan.")
        if self.instalment_id and (
            self.instalment.school_id != self.school_id
            or self.instalment.payment_plan_id != self.payment_plan_id
        ):
            raise ValidationError("Notification instalment must match its plan.")
