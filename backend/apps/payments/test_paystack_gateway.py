from django.test import SimpleTestCase, override_settings

from apps.payments.gateways.paystack import (
    PaymentProviderError,
    _request,
)


class PaystackGatewayConfigurationTests(SimpleTestCase):
    @override_settings(
        PAYSTACK_SECRET_KEY="sk_live_never-use",
        PAYMENT_LIVE_PROCESSING_ENABLED=False,
        PAYSTACK_API_BASE_URL="https://api.paystack.co",
    )
    def test_live_secret_is_rejected_before_network_access(self):
        with self.assertRaisesMessage(
            PaymentProviderError,
            "Live Paystack processing is disabled.",
        ):
            _request("GET", "/transaction/verify/test-reference")

    @override_settings(
        PAYSTACK_SECRET_KEY="sk_test_local",
        PAYMENT_LIVE_PROCESSING_ENABLED=False,
        PAYSTACK_API_BASE_URL="https://untrusted.example",
    )
    def test_provider_secret_is_not_sent_to_unapproved_api_host(self):
        with self.assertRaisesMessage(
            PaymentProviderError,
            "Paystack API host configuration is invalid.",
        ):
            _request("GET", "/transaction/verify/test-reference")
