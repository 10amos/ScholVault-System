import hashlib
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.wallets.models import Wallet

ZERO = Decimal("0.00")


def get_wallet_account(wallet):
    account, _ = LedgerAccount.objects.get_or_create(
        school=wallet.school,
        wallet=wallet,
        defaults={
            "parent": wallet.parent,
            "code": f"WALLET:{wallet.pk}",
            "name": f"Parent wallet {wallet.pk}",
            "kind": LedgerAccount.Kind.PARENT_WALLET_LIABILITY,
            "currency": wallet.currency,
        },
    )
    return account


def get_school_account(*, school, kind, currency="NGN"):
    code = f"{kind}:{currency}"
    account, _ = LedgerAccount.objects.get_or_create(
        school=school,
        code=code,
        defaults={
            "name": kind.replace("_", " ").title(),
            "kind": kind,
            "currency": currency,
        },
    )
    return account


def get_wallet_balance(wallet):
    account = get_wallet_account(wallet)
    entries = LedgerEntry.objects.filter(
        account=account,
        journal__status=LedgerJournal.Status.POSTED,
    )
    credits = (
        entries.filter(side=LedgerEntry.Side.CREDIT).aggregate(total=Sum("amount"))[
            "total"
        ]
        or ZERO
    )
    debits = (
        entries.filter(side=LedgerEntry.Side.DEBIT).aggregate(total=Sum("amount"))[
            "total"
        ]
        or ZERO
    )
    return credits - debits


@transaction.atomic
def post_journal(
    *,
    school,
    reference,
    transaction_type,
    amount,
    currency,
    description,
    entries,
    wallet=None,
    parent=None,
    actor=None,
    reversal_of=None,
    metadata=None,
):
    if isinstance(amount, float):
        raise TypeError("Financial values must not use floating-point numbers.")
    amount = Decimal(amount).quantize(Decimal("0.01"))
    if wallet is not None:
        wallet = (
            Wallet.objects.select_for_update()
            .select_related(
                "school",
                "parent",
            )
            .get(pk=wallet.pk)
        )
        if wallet.school_id != school.pk or wallet.currency != currency:
            raise ValidationError(
                "The journal wallet must match its school and currency."
            )
    journal, created = LedgerJournal.objects.get_or_create(
        reference=reference,
        defaults={
            "school": school,
            "wallet": wallet,
            "parent": parent,
            "recorded_by": actor,
            "transaction_type": transaction_type,
            "amount": amount,
            "currency": currency,
            "description": description,
            "reversal_of": reversal_of,
            "metadata": metadata or {},
        },
    )
    if not created:
        if (
            journal.status == LedgerJournal.Status.POSTED
            and journal.school_id == school.pk
            and journal.wallet_id == (wallet.pk if wallet else None)
            and journal.parent_id == (parent.pk if parent else None)
            and journal.amount == amount
            and journal.currency == currency
            and journal.transaction_type == transaction_type
        ):
            return journal
        raise ValidationError({"reference": "This journal reference is already used."})

    journal.full_clean()
    debits = ZERO
    credits = ZERO
    wallet_delta = ZERO
    wallet_account = get_wallet_account(wallet) if wallet is not None else None
    entries_to_create = []
    for item in entries:
        account = item["account"]
        side = item["side"]
        raw_amount = item["amount"]
        if isinstance(raw_amount, float):
            raise TypeError("Financial values must not use floating-point numbers.")
        entry_amount = Decimal(raw_amount).quantize(Decimal("0.01"))
        if account.school_id != school.pk or account.currency != currency:
            raise ValidationError(
                "Ledger entries must match the journal school and currency."
            )
        if entry_amount <= ZERO:
            raise ValidationError("Ledger entry amounts must be positive.")
        if side == LedgerEntry.Side.DEBIT:
            debits += entry_amount
            if wallet_account and account.pk == wallet_account.pk:
                wallet_delta -= entry_amount
        elif side == LedgerEntry.Side.CREDIT:
            credits += entry_amount
            if wallet_account and account.pk == wallet_account.pk:
                wallet_delta += entry_amount
        else:
            raise ValidationError("Choose a valid ledger entry side.")
        entries_to_create.append(
            LedgerEntry(
                journal=journal,
                account=account,
                side=side,
                amount=entry_amount,
            )
        )
    if len(entries_to_create) < 2 or debits != amount or credits != amount:
        raise ValidationError(
            "A posted journal requires balanced debits and credits equal to its amount."
        )
    if wallet_account and wallet_delta not in {amount, -amount}:
        raise ValidationError("A wallet journal must move its full amount to one side.")
    if wallet_account and get_wallet_balance(wallet) + wallet_delta < ZERO:
        raise ValidationError("The journal would create a negative wallet balance.")
    LedgerEntry.objects.bulk_create(entries_to_create)
    journal.status = LedgerJournal.Status.POSTED
    journal.posted_at = timezone.now()
    journal.save(update_fields=["status", "posted_at", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=journal,
        new_values={
            "reference": journal.reference,
            "transaction_type": journal.transaction_type,
            "amount": journal.amount,
            "currency": journal.currency,
            "wallet_id": str(wallet.pk) if wallet else None,
            "parent_id": str(parent.pk) if parent else None,
        },
    )
    return journal


@transaction.atomic
def reverse_journal(*, journal_id, reference, description, actor=None):
    original = LedgerJournal.objects.select_for_update().get(pk=journal_id)
    if original.status != LedgerJournal.Status.POSTED:
        raise ValidationError("Only posted journals can be reversed.")
    if original.reversals.exists():
        raise ValidationError("This journal has already been reversed.")
    reversal_entries = [
        {
            "account": entry.account,
            "side": (
                LedgerEntry.Side.CREDIT
                if entry.side == LedgerEntry.Side.DEBIT
                else LedgerEntry.Side.DEBIT
            ),
            "amount": entry.amount,
        }
        for entry in original.entries.all()
    ]
    return post_journal(
        school=original.school,
        reference=reference,
        transaction_type=LedgerJournal.TransactionType.REVERSAL,
        amount=original.amount,
        currency=original.currency,
        description=description,
        entries=reversal_entries,
        wallet=original.wallet,
        parent=original.parent,
        actor=actor,
        reversal_of=original,
        metadata={"reverses": original.reference},
    )


@transaction.atomic
def reverse_journal_idempotently(
    *,
    journal_id,
    school,
    idempotency_key,
    reason,
    actor,
):
    if not 8 <= len(idempotency_key) <= 100:
        raise ValidationError(
            {"Idempotency-Key": "Use an idempotency key between 8 and 100 characters."}
        )
    if not reason or len(reason) > 255:
        raise ValidationError({"reason": "Provide a reason of at most 255 characters."})

    original = LedgerJournal.objects.select_for_update().get(
        pk=journal_id,
        school=school,
    )
    reference = (
        f"REV-{original.pk}-{hashlib.sha256(idempotency_key.encode()).hexdigest()[:24]}"
    )
    existing = original.reversals.first()
    if existing is not None:
        if existing.reference == reference:
            return existing
        raise ValidationError("This journal has already been reversed.")

    if original.transaction_type != LedgerJournal.TransactionType.ADJUSTMENT:
        raise ValidationError(
            "Only financial adjustment journals can be reversed through this API. "
            "Payments, refunds, charges, and settlements require dedicated workflows."
        )
    return reverse_journal(
        journal_id=original.pk,
        reference=reference,
        description=f"Reversal: {reason.strip()}",
        actor=actor,
    )


@transaction.atomic
def post_financial_adjustment(
    *,
    school,
    debit_account_id,
    credit_account_id,
    amount,
    reason,
    idempotency_key,
    actor,
):
    if isinstance(amount, float):
        raise TypeError("Financial values must not use floating-point numbers.")
    amount = Decimal(amount)
    if amount <= ZERO or amount != amount.quantize(Decimal("0.01")):
        raise ValidationError(
            {"amount": "Adjustment amount must be positive with two decimal places."}
        )
    if not reason or len(reason) > 200:
        raise ValidationError({"reason": "Provide a reason of at most 200 characters."})
    if not 8 <= len(idempotency_key) <= 100:
        raise ValidationError(
            {"Idempotency-Key": "Use an idempotency key between 8 and 100 characters."}
        )
    if debit_account_id == credit_account_id:
        raise ValidationError("Select two different ledger accounts.")

    accounts = {
        account.pk: account
        for account in LedgerAccount.objects.select_for_update().filter(
            school=school,
            wallet__isnull=True,
            pk__in=[debit_account_id, credit_account_id],
        )
    }
    if len(accounts) != 2:
        raise ValidationError("Both adjustment accounts must belong to this school.")
    debit_account = accounts[debit_account_id]
    credit_account = accounts[credit_account_id]
    if debit_account.currency != credit_account.currency:
        raise ValidationError("Adjustment accounts must use the same currency.")

    key_digest = hashlib.sha256(idempotency_key.encode()).hexdigest()[:24]
    reference = f"ADJ-{school.pk}-{key_digest}"
    metadata = {
        "reason": reason.strip(),
        "debit_account_id": str(debit_account.pk),
        "credit_account_id": str(credit_account.pk),
        "idempotency_digest": key_digest,
    }
    existing = LedgerJournal.objects.filter(reference=reference).first()
    if existing is not None:
        if (
            existing.school_id == school.pk
            and existing.transaction_type == LedgerJournal.TransactionType.ADJUSTMENT
            and existing.amount == amount
            and existing.currency == debit_account.currency
            and existing.metadata == metadata
        ):
            return existing
        raise ValidationError(
            {"Idempotency-Key": "This key was already used for another adjustment."}
        )

    return post_journal(
        school=school,
        reference=reference,
        transaction_type=LedgerJournal.TransactionType.ADJUSTMENT,
        amount=amount,
        currency=debit_account.currency,
        description=f"Adjustment: {reason.strip()}"[:255],
        actor=actor,
        entries=[
            {
                "account": debit_account,
                "side": LedgerEntry.Side.DEBIT,
                "amount": amount,
            },
            {
                "account": credit_account,
                "side": LedgerEntry.Side.CREDIT,
                "amount": amount,
            },
        ],
        metadata=metadata,
    )
