from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import SchoolScopedModel


class Wallet(SchoolScopedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        CLOSED = "CLOSED", "Closed"

    parent = models.ForeignKey(
        "parents.Parent",
        on_delete=models.PROTECT,
        related_name="wallets",
    )
    currency = models.CharField(max_length=3, default="NGN")
    status = models.CharField(
        max_length=9,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    class Meta:
        ordering = ["school_id", "parent_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "parent"],
                name="wallet_school_parent_uq",
            ),
            models.CheckConstraint(
                condition=models.Q(currency="NGN"),
                name="wallet_currency_ngn_only",
            ),
        ]
        indexes = [models.Index(fields=["school", "status"], name="wallet_status_idx")]

    def clean(self):
        super().clean()
        if self.parent_id and self.parent.school_id != self.school_id:
            raise ValidationError("A wallet parent must belong to its school.")
        if self.currency != "NGN":
            raise ValidationError("Only NGN wallets are currently supported.")

    @property
    def balance(self) -> Decimal:
        from apps.ledger.services import get_wallet_balance

        return get_wallet_balance(self)

    @property
    def available_balance(self) -> Decimal:
        return self.balance

    def __str__(self):
        return f"{self.parent.user.email} — {self.school.name} ({self.currency})"
