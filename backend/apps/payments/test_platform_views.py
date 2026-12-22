from datetime import timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.parents.services import register_parent
from apps.payments.models import PaymentIntent, PaymentWebhookEvent
from apps.schools.services import create_school
from apps.wallets.models import Wallet


class PlatformPaymentOverviewApiTests(TestCase):
    def setUp(self):
        self.school = create_school(
            name="North Academy",
            school_code="NORTH",
        )
        self.superuser = User.objects.create_superuser(
            email="platform-admin@example.test",
            password="test-password",
        )
        school_admin = User.objects.create_user(
            email="school-admin@example.test",
            password="test-password",
        )
        assign_school_role(
            user=school_admin,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        parent_user = User.objects.create_user(
            email="parent@example.test",
            password="test-password",
        )
        parent = register_parent(user=parent_user, school=self.school)
        wallet = Wallet.objects.get(school=self.school, parent=parent)
        self.intent = PaymentIntent.objects.create(
            school=self.school,
            parent=parent,
            wallet=wallet,
            reference="SV-PLATFORM-001",
            idempotency_key="platform-deposit-key",
            amount=Decimal("1250.00"),
            status=PaymentIntent.Status.SUCCESSFUL,
            verified_at=timezone.now() - timedelta(hours=2),
        )
        processed_at = timezone.now()
        self.processed_event = PaymentWebhookEvent.objects.create(
            provider=PaymentIntent.Provider.PAYSTACK,
            event_key="a" * 64,
            event_type="charge.success",
            reference=self.intent.reference,
            signature_valid=True,
            status=PaymentWebhookEvent.Status.PROCESSED,
            payload={"customer": "private-data-must-not-be-returned"},
            processed_at=processed_at,
        )
        PaymentWebhookEvent.objects.filter(pk=self.processed_event.pk).update(
            received_at=processed_at - timedelta(milliseconds=180)
        )
        PaymentWebhookEvent.objects.create(
            provider=PaymentIntent.Provider.PAYSTACK,
            event_key="b" * 64,
            event_type="charge.failed",
            reference="SV-UNMATCHED",
            signature_valid=False,
            status=PaymentWebhookEvent.Status.REJECTED,
            payload={"customer": "private-data-must-not-be-returned"},
        )
        self.client = APIClient()

    def test_platform_payment_data_is_restricted_to_platform_superusers(self):
        url = "/api/v1/payments/platform-overview/"
        self.assertEqual(self.client.get(url).status_code, 401)

        school_admin = User.objects.get(email="school-admin@example.test")
        self.client.force_authenticate(school_admin)
        self.assertEqual(self.client.get(url).status_code, 403)

    @override_settings(
        PAYMENT_PROVIDER="PAYSTACK",
        PAYSTACK_SECRET_KEY="sk_test_platform",
        PAYMENT_LIVE_PROCESSING_ENABLED=False,
    )
    def test_returns_aggregates_and_sanitized_webhook_events(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.get(
            "/api/v1/payments/platform-overview/?limit=25&offset=0"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["summary"]["verified_deposits_24h_count"],
            1,
        )
        self.assertEqual(
            response.data["summary"]["verified_deposits_24h_amount"],
            "1250.00",
        )
        self.assertEqual(response.data["summary"]["webhook_events_24h_count"], 2)
        self.assertEqual(response.data["summary"]["processed_webhooks_24h_count"], 1)
        self.assertEqual(response.data["summary"]["rejected_webhooks_24h_count"], 1)
        self.assertEqual(response.data["summary"]["webhook_processing_rate_24h"], 50)
        self.assertEqual(response.data["providers"][0]["state"], "SANDBOX_CONFIGURED")
        self.assertFalse(response.data["providers"][0]["live_processing_enabled"])
        response_text = str(response.data)
        self.assertNotIn("sk_test_platform", response_text)
        self.assertNotIn("private-data-must-not-be-returned", response_text)

        processed = next(
            event
            for event in response.data["events"]
            if event["event_key"] == self.processed_event.event_key
        )
        self.assertEqual(processed["school_name"], self.school.name)
        self.assertEqual(processed["processing_time_ms"], 180)
        self.assertNotIn("payload", processed)
        self.assertNotIn("error", processed)

    def test_search_and_status_filters_are_applied_to_webhook_events(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.get(
            "/api/v1/payments/platform-overview/"
            "?limit=25&offset=0&search=North&status=processed"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["pagination"]["count"], 1)
        self.assertEqual(
            response.data["events"][0]["event_key"],
            self.processed_event.event_key,
        )

        invalid = self.client.get("/api/v1/payments/platform-overview/?status=retrying")
        self.assertEqual(invalid.status_code, 400)
