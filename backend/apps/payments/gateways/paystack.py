import hashlib
import hmac
import json
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from django.conf import settings


class PaymentProviderError(Exception):
    pass


def _request(method, path, payload=None):
    secret_key = settings.PAYSTACK_SECRET_KEY
    if not secret_key or secret_key.startswith("replace-with-"):
        raise PaymentProviderError("Paystack sandbox credentials are not configured.")
    if settings.PAYMENT_LIVE_PROCESSING_ENABLED or secret_key.startswith("sk_live_"):
        raise PaymentProviderError("Live Paystack processing is disabled.")
    api_parts = urlsplit(settings.PAYSTACK_API_BASE_URL)
    if (
        api_parts.scheme != "https"
        or api_parts.hostname != "api.paystack.co"
        or api_parts.port is not None
        or api_parts.username is not None
        or api_parts.password is not None
        or api_parts.path not in ("", "/")
        or api_parts.query
        or api_parts.fragment
    ):
        raise PaymentProviderError("Paystack API host configuration is invalid.")
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"{settings.PAYSTACK_API_BASE_URL.rstrip('/')}{path}",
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
        raise PaymentProviderError("Paystack request failed.") from exc
    if not isinstance(result, dict) or not result.get("status"):
        raise PaymentProviderError("Paystack did not accept the request.")
    data = result.get("data")
    if not isinstance(data, dict):
        raise PaymentProviderError("Paystack returned an invalid response.")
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
    minor_amount = int(Decimal(amount) * Decimal("100"))
    result = _request(
        "POST",
        "/transaction/initialize",
        {
            "email": email,
            "amount": minor_amount,
            "reference": reference,
            "currency": currency,
            "callback_url": callback_url,
            "metadata": metadata,
        },
    )
    checkout_url = result.get("authorization_url")
    provider_reference = result.get("reference")
    try:
        checkout_parts = (
            urlsplit(checkout_url) if isinstance(checkout_url, str) else None
        )
    except ValueError as exc:
        raise PaymentProviderError(
            "Paystack returned an invalid checkout response."
        ) from exc
    if (
        checkout_parts is None
        or checkout_parts.scheme != "https"
        or checkout_parts.hostname != "checkout.paystack.com"
        or provider_reference != reference
    ):
        raise PaymentProviderError("Paystack returned an invalid checkout response.")
    return {
        "checkout_url": checkout_url,
        "provider_reference": provider_reference,
        "status": "initialized",
    }


def verify_transaction(reference, *, transaction_id=None):
    del transaction_id
    result = _request(
        "GET",
        f"/transaction/verify/{quote(reference, safe='')}",
    )
    return {
        "reference": result.get("reference"),
        "status": result.get("status"),
        "amount": result.get("amount"),
        "currency": result.get("currency"),
        "transaction_id": result.get("id"),
    }


def verify_webhook_signature(raw_body, signature):
    secret_key = settings.PAYSTACK_SECRET_KEY
    if not secret_key or not signature:
        return False
    expected = hmac.new(
        secret_key.encode("utf-8"),
        raw_body,
        hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
