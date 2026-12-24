import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.ledger.services import (
    get_school_account,
    get_wallet_account,
    post_journal,
)
from apps.notifications.tasks import send_financial_notification
from apps.payments.gateways import paystack
from apps.payments.gateways import flutterwave
from apps.payments.models import PaymentIntent
from apps.wallets.models import Wallet


class PaymentInitializationInProgress(Exception):
    pass


def _configured_provider():
    return _provider_for(settings.PAYMENT_PROVIDER)


def _provider_for(provider_code):
    providers = {
        PaymentIntent.Provider.PAYSTACK: paystack,
        PaymentIntent.Provider.FLUTTERWAVE: flutterwave,
    }
    try:
        return providers[provider_code]
    except KeyError as exc:
        raise paystack.PaymentProviderError(
            "The configured payment provider is unsupported."
        ) from exc


def initialize_wallet_deposit(*, wallet, amount, idempotency_key):
    provider = _configured_provider()
    amount = Decimal(amount).quantize(Decimal("0.01"))
    if amount <= 0:
        raise ValidationError({"amount": "Deposit amount must be positive."})
    if len(idempotency_key) < 8 or len(idempotency_key) > 100:
        raise ValidationError(
            {"Idempotency-Key": "Use an idempotency key between 8 and 100 characters."}
        )

    with transaction.atomic():
        wallet = (
            Wallet.objects.select_for_update()
            .select_related(
                "school",
                "parent__user",
            )
            .get(pk=wallet.pk)
        )
        if wallet.status != Wallet.Status.ACTIVE:
            raise ValidationError("Deposits are unavailable for this wallet.")
        intent = (
            PaymentIntent.objects.select_for_update()
            .filter(wallet=wallet, idempotency_key=idempotency_key)
            .first()
        )
        if intent:
            if intent.amount != amount:
                raise ValidationError(
                    {"Idempotency-Key": "This key was already used for another amount."}
                )
            if intent.checkout_url or intent.status in {
                PaymentIntent.Status.SUCCESSFUL,
                PaymentIntent.Status.FAILED,
                PaymentIntent.Status.ABANDONED,
            }:
                return intent
            if (
                intent.status == PaymentIntent.Status.INITIALIZING
                and timezone.now() - intent.updated_at < timedelta(minutes=2)
            ):
                raise PaymentInitializationInProgress(
                    "Payment initialization with this key is already in progress."
                )
            intent.status = PaymentIntent.Status.INITIALIZING
            intent.failure_reason = ""
            intent.save(
                update_fields=["status", "failure_reason", "updated_at"],
            )
        else:
            reference = f"SV-{uuid.uuid4().hex.upper()}"
            provider_code = settings.PAYMENT_PROVIDER
            provider = _provider_for(provider_code)
            intent = PaymentIntent.objects.create(
                school=wallet.school,
                parent=wallet.parent,
                wallet=wallet,
                reference=reference,
                idempotency_key=idempotency_key,
                provider=provider_code,
                amount=amount,
                currency=wallet.currency,
                status=PaymentIntent.Status.INITIALIZING,
            )

    provider = _provider_for(intent.provider)
    callback_url = (
        f"{settings.FRONTEND_URL.rstrip('/')}/parent/wallet/deposit"
        f"?reference={intent.reference}"
    )
    try:
        result = provider.initialize_transaction(
            email=wallet.parent.user.email,
            amount=intent.amount,
            reference=intent.reference,
            currency=intent.currency,
            callback_url=callback_url,
            metadata={
                "wallet_id": str(wallet.pk),
                "school_id": str(wallet.school_id),
            },
        )
    except paystack.PaymentProviderError:
        with transaction.atomic():
            locked_intent = PaymentIntent.objects.select_for_update().get(pk=intent.pk)
            if locked_intent.status != PaymentIntent.Status.SUCCESSFUL:
                locked_intent.status = PaymentIntent.Status.PENDING
                locked_intent.failure_reason = "Payment initialization failed."
                locked_intent.save(
                    update_fields=["status", "failure_reason", "updated_at"],
                )
        raise

    with transaction.atomic():
        locked_intent = PaymentIntent.objects.select_for_update().get(pk=intent.pk)
        if locked_intent.status != PaymentIntent.Status.SUCCESSFUL:
            locked_intent.checkout_url = result["checkout_url"]
            locked_intent.provider_reference = result["provider_reference"]
            locked_intent.provider_response = {"status": result["status"]}
            locked_intent.status = PaymentIntent.Status.PENDING
            locked_intent.failure_reason = ""
            locked_intent.save(
                update_fields=[
                    "checkout_url",
                    "provider_reference",
                    "provider_response",
                    "status",
                    "failure_reason",
                    "updated_at",
                ],
            )
        return locked_intent


def _verified_amount_matches(intent, result):
    try:
        amount = int(result["amount"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValidationError(
            "Provider verification omitted the transaction amount."
        ) from exc
    expected_amount = int(intent.amount * Decimal("100"))
    if result.get("reference") != intent.reference:
        raise ValidationError("Provider verification returned a different reference.")
    if result.get("currency") != intent.currency or amount != expected_amount:
        raise ValidationError("Provider verification amount or currency did not match.")


def _notify_after_commit(intent, successful):
    recipients = [intent.parent.user.email]
    if intent.school.email:
        recipients.append(intent.school.email)
    if successful:
        subject = f"Wallet deposit received — {intent.school.name}"
        body = (
            f"A deposit of {intent.currency} {intent.amount} was verified and "
            f"credited to wallet {intent.wallet_id}. Reference: {intent.reference}."
        )
    else:
        subject = f"Wallet deposit update — {intent.school.name}"
        body = (
            f"The deposit attempt {intent.reference} is {intent.status.lower()}. "
            "Check your ScholVault wallet for the latest status."
        )
    transaction.on_commit(
        lambda: send_financial_notification.delay(subject, body, recipients),
        robust=True,
    )


@transaction.atomic
def apply_verified_deposit(*, reference, result):
    wallet_id = PaymentIntent.objects.values_list("wallet_id", flat=True).get(
        reference=reference
    )
    Wallet.objects.select_for_update().get(pk=wallet_id)
    intent = (
        PaymentIntent.objects.select_for_update()
        .select_related("school", "parent__user", "wallet")
        .get(reference=reference)
    )
    if intent.status == PaymentIntent.Status.SUCCESSFUL:
        return intent
    _verified_amount_matches(intent, result)
    provider_status = result.get("status")
    if provider_status == "success":
        if intent.wallet.status != Wallet.Status.ACTIVE:
            raise ValidationError("The destination wallet is not active.")
        clearing_account = get_school_account(
            school=intent.school,
            kind=LedgerAccount.Kind.GATEWAY_CLEARING,
            currency=intent.currency,
        )
        wallet_account = get_wallet_account(intent.wallet)
        post_journal(
            school=intent.school,
            reference=f"{intent.provider}:{intent.reference}",
            transaction_type=LedgerJournal.TransactionType.DEPOSIT,
            amount=intent.amount,
            currency=intent.currency,
            description=f"Verified {intent.get_provider_display()} wallet deposit",
            entries=[
                {
                    "account": clearing_account,
                    "side": LedgerEntry.Side.DEBIT,
                    "amount": intent.amount,
                },
                {
                    "account": wallet_account,
                    "side": LedgerEntry.Side.CREDIT,
                    "amount": intent.amount,
                },
            ],
            wallet=intent.wallet,
            parent=intent.parent,
            actor=intent.parent.user,
            metadata={
                "provider": intent.provider,
                "provider_transaction_id": str(result.get("transaction_id") or ""),
            },
        )
        intent.status = PaymentIntent.Status.SUCCESSFUL
        intent.verified_at = timezone.now()
        intent.provider_response = {
            "status": provider_status,
            "transaction_id": str(result.get("transaction_id") or ""),
        }
        intent.failure_reason = ""
        intent.save(
            update_fields=[
                "status",
                "verified_at",
                "provider_response",
                "failure_reason",
                "updated_at",
            ],
        )
        _notify_after_commit(intent, successful=True)
    elif provider_status in {"failed", "abandoned"}:
        intent.status = (
            PaymentIntent.Status.ABANDONED
            if provider_status == "abandoned"
            else PaymentIntent.Status.FAILED
        )
        intent.provider_response = {"status": provider_status}
        intent.failure_reason = f"Provider reported {provider_status}."
        intent.verified_at = timezone.now()
        intent.save(
            update_fields=[
                "status",
                "provider_response",
                "failure_reason",
                "verified_at",
                "updated_at",
            ],
        )
        _notify_after_commit(intent, successful=False)
    else:
        intent.status = PaymentIntent.Status.PENDING
        intent.provider_response = {"status": provider_status or "pending"}
        intent.save(update_fields=["status", "provider_response", "updated_at"])
    return intent


def verify_and_process_deposit(reference, *, transaction_id=None, provider_code=None):
    intent = PaymentIntent.objects.get(reference=reference)
    if provider_code and intent.provider != provider_code:
        raise PaymentIntent.DoesNotExist
    provider = _provider_for(intent.provider)
    if intent.provider == PaymentIntent.Provider.FLUTTERWAVE:
        transaction_id = transaction_id or intent.provider_reference
    result = provider.verify_transaction(reference, transaction_id=transaction_id)
    if (
        intent.provider == PaymentIntent.Provider.FLUTTERWAVE
        and not intent.provider_reference
        and result.get("transaction_id") is not None
    ):
        _verified_amount_matches(intent, result)
        intent.provider_reference = str(result["transaction_id"])
        intent.save(update_fields=["provider_reference", "updated_at"])
    return apply_verified_deposit(reference=reference, result=result)
