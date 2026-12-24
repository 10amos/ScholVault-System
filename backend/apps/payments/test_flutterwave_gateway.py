from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from apps.payments.gateways import flutterwave
from apps.payments.gateways.paystack import PaymentProviderError


class FlutterwaveGatewayTests(SimpleTestCase):
    @override_settings(
        FLUTTERWAVE_SECRET_KEY="FLWSECK-live-never-use",
        PAYMENT_LIVE_PROCESSING_ENABLED=False,
    )
    def test_live_secret_is_rejected_before_network_access(self):
        with self.assertRaisesMessage(
            PaymentProviderError,
            "Live Flutterwave processing is disabled.",
        ):
            flutterwave._request("GET", "/transactions/1/verify")

    @override_settings(
        FLUTTERWAVE_SECRET_KEY="FLWSECK_TEST-abc",
        PAYMENT_LIVE_PROCESSING_ENABLED=False,
    )
    def test_verify_normalizes_status_and_minor_unit_amount(self):
        with patch.object(
            flutterwave,
            "_request",
            return_value={
                "id": 123,
                "tx_ref": "SV-REF",
                "status": "successful",
                "amount": 1250.5,
                "currency": "NGN",
            },
        ):
            result = flutterwave.verify_transaction("SV-REF", transaction_id="123")

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["amount"], 125050)
        self.assertEqual(result["reference"], "SV-REF")

    def test_verify_requires_numeric_transaction_id(self):
        with self.assertRaises(PaymentProviderError):
            flutterwave.verify_transaction("SV-REF", transaction_id="abc")

    @override_settings(FLUTTERWAVE_SECRET_HASH="hash-value")
    def test_webhook_signature_uses_secret_hash(self):
        self.assertTrue(flutterwave.verify_webhook_signature(b"{}", "hash-value"))
        self.assertFalse(flutterwave.verify_webhook_signature(b"{}", "wrong"))
        self.assertFalse(flutterwave.verify_webhook_signature(b"{}", ""))

    @override_settings(
        FLUTTERWAVE_SECRET_KEY="FLWSECK_TEST-abc",
        PAYMENT_LIVE_PROCESSING_ENABLED=False,
    )
    def test_checkout_url_must_be_flutterwave_hosted(self):
        with patch.object(
            flutterwave,
            "_request",
            return_value={"link": "https://evil.example/v3/hosted/pay/x"},
        ):
            with self.assertRaises(PaymentProviderError):
                flutterwave.initialize_transaction(
                    email="p@example.com",
                    amount="10.00",
                    reference="SV-REF",
                    currency="NGN",
                    callback_url="http://localhost:3000/cb",
                    metadata={},
                )
        with patch.object(
            flutterwave,
            "_request",
            return_value={"link": "https://checkout.flutterwave.com/v3/hosted/pay/x"},
        ):
            result = flutterwave.initialize_transaction(
                email="p@example.com",
                amount="10.00",
                reference="SV-REF",
                currency="NGN",
                callback_url="http://localhost:3000/cb",
                metadata={},
            )
        self.assertEqual(result["status"], "initialized")
