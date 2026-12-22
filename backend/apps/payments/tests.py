import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.ledger.models import LedgerEntry, LedgerJournal
from apps.ledger.services import get_wallet_balance
from apps.parents.services import register_parent
from apps.payments.models import PaymentIntent, PaymentWebhookEvent
from apps.schools.services import create_school
from apps.wallets.models import Wallet


class PaystackWalletDepositTests(TestCase):
    def setUp(self):
        self.school = create_school(
            name="Payments School",
            school_code="PAYMENTS",
        )
        self.parent_user = User.objects.create_user(
            email="payments-parent@school.test",
            password="test-password",
        )
        self.parent = register_parent(user=self.parent_user, school=self.school)
        self.wallet = Wallet.objects.get(school=self.school, parent=self.parent)
        assign_school_role(
            user=self.parent_user,
            school=self.school,
            role=SchoolMembership.Role.PARENT,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.parent_user)
        self.client.cookies["scholvault_active_school"] = str(self.school.pk)
        self.initialize_url = "/api/v1/payments/initialize/"

    def initialize(self, key="deposit-test-key-001", amount="100.00"):
        return self.client.post(
            self.initialize_url,
            {"wallet_id": str(self.wallet.pk), "amount": amount},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

    @patch("apps.payments.gateway_services.paystack.initialize_transaction")
    def test_initialization_is_idempotent_and_returns_hosted_checkout(self, gateway):
        gateway.return_value = {
            "checkout_url": "https://checkout.paystack.com/sandbox",
            "provider_reference": "SV-PAYMENTS-001",
            "status": "initialized",
        }

        first = self.initialize()
        retry = self.initialize()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(first.data["reference"], retry.data["reference"])
        self.assertEqual(
            first.data["checkout_url"],
            "https://checkout.paystack.com/sandbox",
        )
        self.assertEqual(gateway.call_count, 1)
        self.assertEqual(PaymentIntent.objects.count(), 1)

    @patch("apps.payments.gateway_services.paystack.initialize_transaction")
    def test_idempotency_key_cannot_be_reused_for_another_amount(self, gateway):
        gateway.return_value = {
            "checkout_url": "https://checkout.paystack.com/sandbox",
            "provider_reference": "SV-PAYMENTS-002",
            "status": "initialized",
        }
        self.assertEqual(self.initialize().status_code, 200)

        response = self.initialize(amount="200.00")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(gateway.call_count, 1)

    @patch("apps.payments.gateway_services.paystack.verify_transaction")
    @patch("apps.payments.gateway_services.paystack.initialize_transaction")
    def test_failed_provider_verification_never_credits_wallet(
        self,
        initialize,
        verify,
    ):
        initialize.return_value = {
            "checkout_url": "https://checkout.paystack.com/sandbox",
            "provider_reference": "SV-PAYMENTS-FAILED",
            "status": "initialized",
        }
        created = self.initialize(key="deposit-test-key-failed")
        verify.return_value = {
            "reference": created.data["reference"],
            "status": "failed",
            "amount": 10000,
            "currency": "NGN",
            "transaction_id": 321,
        }

        response = self.client.get(
            f"/api/v1/payments/{created.data['reference']}/status/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], PaymentIntent.Status.FAILED)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("0.00"))
        self.assertFalse(LedgerJournal.objects.exists())

    def test_parent_cannot_read_another_parents_payment_intent(self):
        other_user = User.objects.create_user(
            email="other-payments-parent@school.test",
            password="test-password",
        )
        other_parent = register_parent(user=other_user, school=self.school)
        other_wallet = Wallet.objects.get(school=self.school, parent=other_parent)
        intent = PaymentIntent.objects.create(
            school=self.school,
            parent=other_parent,
            wallet=other_wallet,
            reference="SV-OTHER-PARENT-001",
            idempotency_key="other-parent-key-001",
            amount=Decimal("10.00"),
        )

        response = self.client.get(f"/api/v1/payments/{intent.reference}/status/")

        self.assertEqual(response.status_code, 404)

    @patch("apps.payments.gateway_services.paystack.verify_transaction")
    @patch("apps.payments.gateway_services.paystack.initialize_transaction")
    def test_verified_success_posts_one_balanced_deposit(self, initialize, verify):
        initialize.return_value = {
            "checkout_url": "https://checkout.paystack.com/sandbox",
            "provider_reference": "SV-PAYMENTS-003",
            "status": "initialized",
        }
        created = self.initialize(key="deposit-test-key-003")
        verify.return_value = {
            "reference": created.data["reference"],
            "status": "success",
            "amount": 10000,
            "currency": "NGN",
            "transaction_id": 321,
        }

        response = self.client.get(
            f"/api/v1/payments/{created.data['reference']}/status/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], PaymentIntent.Status.SUCCESSFUL)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("100.00"))
        journal = LedgerJournal.objects.get(
            reference=f"PAYSTACK:{created.data['reference']}"
        )
        self.assertEqual(
            journal.entries.filter(side=LedgerEntry.Side.DEBIT).count(),
            1,
        )
        self.assertEqual(
            journal.entries.filter(side=LedgerEntry.Side.CREDIT).count(),
            1,
        )

        repeated = self.client.get(
            f"/api/v1/payments/{created.data['reference']}/status/"
        )
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(LedgerJournal.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("100.00"))
        self.assertEqual(verify.call_count, 2)

    @override_settings(PAYSTACK_SECRET_KEY="test_secret")
    def test_invalid_webhook_signature_is_rejected_and_recorded(self):
        body = json.dumps(
            {"event": "charge.success", "data": {"reference": "SV-INVALID"}}
        ).encode()

        response = self.client.generic(
            "POST",
            "/api/v1/payments/webhooks/paystack/",
            body,
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE="invalid",
        )

        self.assertEqual(response.status_code, 401)
        event = PaymentWebhookEvent.objects.get(
            event_key=hashlib.sha256(body).hexdigest()
        )
        self.assertFalse(event.signature_valid)
        self.assertEqual(event.status, PaymentWebhookEvent.Status.REJECTED)

    @override_settings(PAYSTACK_SECRET_KEY="test_secret")
    @patch("apps.payments.gateway_services.paystack.verify_transaction")
    @patch("apps.payments.gateway_services.paystack.initialize_transaction")
    def test_duplicate_webhook_delivery_cannot_credit_wallet_twice(
        self,
        initialize,
        verify,
    ):
        initialize.return_value = {
            "checkout_url": "https://checkout.paystack.com/sandbox",
            "provider_reference": "SV-PAYMENTS-004",
            "status": "initialized",
        }
        created = self.initialize(key="deposit-test-key-004")
        payload = json.dumps(
            {
                "event": "charge.success",
                "data": {"reference": created.data["reference"]},
            }
        ).encode()
        signature = hmac.new(
            b"test_secret",
            payload,
            hashlib.sha512,
        ).hexdigest()
        verify.return_value = {
            "reference": created.data["reference"],
            "status": "success",
            "amount": 10000,
            "currency": "NGN",
            "transaction_id": 654,
        }

        first = self.client.generic(
            "POST",
            "/api/v1/payments/webhooks/paystack/",
            payload,
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE=signature,
        )
        repeated = self.client.generic(
            "POST",
            "/api/v1/payments/webhooks/paystack/",
            payload,
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE=signature,
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(PaymentWebhookEvent.objects.count(), 1)
        self.assertEqual(LedgerJournal.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("100.00"))
