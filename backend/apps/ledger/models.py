from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import SchoolScopedModel, TimestampedUUIDModel


class LedgerAccount(TimestampedUUIDModel):
    class Kind(models.TextChoices):
        GATEWAY_CLEARING = "GATEWAY_CLEARING", "Gateway clearing"
        PARENT_WALLET_LIABILITY = (
            "PARENT_WALLET_LIABILITY",
            "Parent wallet liability",
        )
        SCHOOL_SETTLEMENT_PAYABLE = (
            "SCHOOL_SETTLEMENT_PAYABLE",
            "School settlement payable",
        )
        PAYMENT_CHARGES = "PAYMENT_CHARGES", "Payment charges"

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="ledger_accounts",
    )
    wallet = models.OneToOneField(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="ledger_account",
        null=True,
        blank=True,
    )
    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="ledger_accounts",
        null=True,
        blank=True,
    )
    code = models.CharField(max_length=80)
    name = models.CharField(max_length=160)
    kind = models.CharField(max_length=32, choices=Kind.choices)
    currency = models.CharField(max_length=3, default="NGN")

    class Meta:
        ordering = ["school_id", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "code"],
                name="ledger_account_school_code_uq",
            ),
        ]

    def clean(self):
        super().clean()
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
            or self.wallet.currency != self.currency
        ):
            raise ValidationError("The ledger account must match its wallet.")

    def __str__(self):
        return f"{self.school_id}:{self.code}"


class LedgerJournal(SchoolScopedModel):
    class TransactionType(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Deposit"
        FEE_PAYMENT = "FEE_PAYMENT", "Fee payment"
        REFUND = "REFUND", "Refund"
        REVERSAL = "REVERSAL", "Reversal"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        SCHOOL_SETTLEMENT = "SCHOOL_SETTLEMENT", "School settlement"
        PAYMENT_CHARGE = "PAYMENT_CHARGE", "Payment charge"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        POSTED = "POSTED", "Posted"

    reference = models.CharField(max_length=100, unique=True)
    wallet = models.ForeignKey(
        "wallets.Wallet",
        on_delete=models.PROTECT,
        related_name="ledger_journals",
        null=True,
        blank=True,
    )
    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="ledger_journals",
        null=True,
        blank=True,
    )
    recorded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="ledger_journals_recorded",
        null=True,
        blank=True,
    )
    transaction_type = models.CharField(max_length=24, choices=TransactionType.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="NGN")
    description = models.CharField(max_length=255)
    status = models.CharField(
        max_length=8,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    reversal_of = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="reversals",
        null=True,
        blank=True,
    )
    metadata = models.JSONField(default=dict, blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["school", "wallet", "-created_at"],
                name="ledger_school_wallet_idx",
            ),
            models.Index(
                fields=["school", "transaction_type", "-created_at"],
                name="ledger_school_type_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0")),
                name="ledger_journal_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["reversal_of"],
                condition=Q(reversal_of__isnull=False),
                name="ledger_single_full_reversal_uq",
            ),
        ]

    def clean(self):
        super().clean()
        if self.wallet_id and (
            self.wallet.school_id != self.school_id
            or self.wallet.parent_id != self.parent_id
            or self.wallet.currency != self.currency
        ):
            raise ValidationError("The journal must match its wallet.")
        if self.parent_id and self.parent.school_id != self.school_id:
            raise ValidationError("The journal parent must belong to its school.")
        if self.reversal_of_id and (
            self.reversal_of.school_id != self.school_id
            or self.reversal_of.currency != self.currency
            or self.reversal_of.status != self.Status.POSTED
        ):
            raise ValidationError(
                "A reversal must reference a posted journal in scope."
            )

    def save(self, *args, **kwargs):
        if self.pk:
            old_status = (
                type(self)
                .objects.filter(pk=self.pk)
                .values_list("status", flat=True)
                .first()
            )
            if old_status == self.Status.POSTED:
                raise ValidationError("Posted journal entries are immutable.")
        if self.status == self.Status.POSTED and self.posted_at is None:
            self.posted_at = timezone.now()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.status == self.Status.POSTED:
            raise ValidationError("Posted journal entries cannot be deleted.")
        return super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} ({self.transaction_type})"


class LedgerEntry(TimestampedUUIDModel):
    class Side(models.TextChoices):
        DEBIT = "DEBIT", "Debit"
        CREDIT = "CREDIT", "Credit"

    journal = models.ForeignKey(
        LedgerJournal,
        on_delete=models.PROTECT,
        related_name="entries",
    )
    account = models.ForeignKey(
        LedgerAccount,
        on_delete=models.PROTECT,
        related_name="entries",
    )
    side = models.CharField(max_length=6, choices=Side.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0")),
                name="ledger_entry_amount_positive",
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.journal_id
            and self.account_id
            and (
                self.account.school_id != self.journal.school_id
                or self.account.currency != self.journal.currency
            )
        ):
            raise ValidationError("Ledger account and journal scopes must match.")

    def save(self, *args, **kwargs):
        if self.journal_id and self.journal.status == LedgerJournal.Status.POSTED:
            raise ValidationError("Entries for a posted journal are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.journal.status == LedgerJournal.Status.POSTED:
            raise ValidationError("Entries for a posted journal cannot be deleted.")
        return super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.side} {self.amount} ({self.journal.reference})"
