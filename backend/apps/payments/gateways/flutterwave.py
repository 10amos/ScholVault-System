import hmac
import json
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings

from apps.payments.gateways.paystack import PaymentProviderError


API_BASE_URL = "https://api.flutterwave.com/v3"


def _request(method, path, payload=None):
    secret_key = settings.FLUTTERWAVE_SECRET_KEY
    if not secret_key or secret_key.startswith("replace-with-"):
        raise PaymentProviderError(
            "Flutterwave sandbox credentials are not configured."
        )
    if (
        settings.PAYMENT_LIVE_PROCESSING_ENABLED
        or not secret_key.startswith("FLWSECK_TEST-")
    ):
        raise PaymentProviderError("Live Flutterwave processing is disabled.")

    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"{API_BASE_URL}{path}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {secret_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=10) as response:
            result = json.loads(response.read())
    except (
        HTTPError,
        URLError,
        TimeoutError,
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
    ) as exc:
        raise PaymentProviderError("Flutterwave request failed.") from exc
    if not isinstance(result, dict) or result.get("status") != "success":
        raise PaymentProviderError("Flutterwave did not accept the request.")
    data = result.get("data")
    if not isinstance(data, dict):
        raise PaymentProviderError("Flutterwave returned an invalid response.")
    return data


def initialize_transaction(
    *,
    email,
    amount,
    reference,
    currency,
    callback_url,
    metadata,
):
    result = _request(
        "POST",
        "/payments",
        {
            "tx_ref": reference,
            "amount": format(Decimal(amount), "f"),
            "currency": currency,
            "redirect_url": callback_url,
            "customer": {"email": email},
            "meta": metadata,
            "customizations": {"title": "ScholVault wallet deposit"},
        },
    )
    checkout_url = result.get("link")
    try:
        checkout_parts = (
            urlsplit(checkout_url) if isinstance(checkout_url, str) else None
        )
    except ValueError as exc:
        raise PaymentProviderError(
            "Flutterwave returned an invalid checkout response."
        ) from exc
    if (
        checkout_parts is None
        or checkout_parts.scheme != "https"
        or checkout_parts.hostname != "checkout.flutterwave.com"
        or checkout_parts.port is not None
        or checkout_parts.username is not None
        or checkout_parts.password is not None
        or not checkout_parts.path.startswith("/v3/hosted/pay/")
        or checkout_parts.query
        or checkout_parts.fragment
    ):
        raise PaymentProviderError(
            "Flutterwave returned an invalid checkout response."
        )
    return {
        "checkout_url": checkout_url,
        "provider_reference": None,
        "status": "initialized",
    }


def verify_transaction(reference, *, transaction_id=None):
    if not transaction_id or not str(transaction_id).isdigit():
        raise PaymentProviderError(
            "Flutterwave transaction ID is required for verification."
        )
    result = _request(
        "GET",
        f"/transactions/{quote(str(transaction_id), safe='')}/verify",
    )
    try:
        amount_in_minor_units = Decimal(str(result["amount"])) * Decimal("100")
        if (
            not amount_in_minor_units.is_finite()
            or amount_in_minor_units != amount_in_minor_units.to_integral_value()
        ):
            raise ValueError("Transaction amount has unsupported precision.")
        amount = int(amount_in_minor_units)
    except (KeyError, ArithmeticError, TypeError, ValueError) as exc:
        raise PaymentProviderError(
            "Flutterwave returned an invalid transaction amount."
        ) from exc
    provider_status = str(result.get("status", "")).lower()
    normalized_status = {
        "successful": "success",
        "failed": "failed",
        "pending": "pending",
        "processing": "pending",
    }.get(provider_status, provider_status)
    return {
        "reference": result.get("tx_ref"),
        "status": normalized_status,
        "amount": amount,
        "currency": result.get("currency"),
        "transaction_id": result.get("id"),
    }


def verify_webhook_signature(raw_body, signature):
    del raw_body
    secret_hash = settings.FLUTTERWAVE_SECRET_HASH
    return bool(secret_hash and signature) and hmac.compare_digest(
        secret_hash,
        signature,
    )
