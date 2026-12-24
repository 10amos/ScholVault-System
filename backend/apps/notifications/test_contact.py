import smtplib
from unittest.mock import patch

from django.conf import settings
from django.core import mail
from django.core.cache import caches
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

CONTACT_TEST_SETTINGS = {
    **settings.REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "contact": "100/hour",
    },
}
TEST_CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "contact-email-tests",
    }
}


@override_settings(
    CACHES=TEST_CACHES,
    CONTACT_INQUIRY_RECIPIENT="sales@example.test",
    DEFAULT_FROM_EMAIL="ScholVault <updates@verified.example>",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    REST_FRAMEWORK=CONTACT_TEST_SETTINGS,
)
class ContactInquiryApiTests(SimpleTestCase):
    def setUp(self):
        caches["default"].clear()
        mail.outbox.clear()
        self.client = APIClient()

    @staticmethod
    def payload(**overrides):
        return {
            "name": "Amina Example",
            "email": "amina@example.test",
            "organisation": "North School",
            "role": "School administrator",
            "enquiry_type": "Sales and onboarding",
            "message": "Please contact me about onboarding.",
            "consent": True,
            **overrides,
        }

    def test_sends_consenting_visitor_to_configured_inbox(self):
        response = self.client.post(
            "/api/v1/contact/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 202, response.data)
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.to, ["sales@example.test"])
        self.assertEqual(sent.from_email, "ScholVault <updates@verified.example>")
        self.assertEqual(sent.reply_to, ["amina@example.test"])
        self.assertIn("North School", sent.body)
        self.assertIn("Please contact me about onboarding.", sent.body)

    def test_rejects_invalid_email_and_missing_consent_without_sending(self):
        invalid_email = self.client.post(
            "/api/v1/contact/",
            self.payload(email="not-an-email"),
            format="json",
        )
        no_consent = self.client.post(
            "/api/v1/contact/",
            self.payload(consent=False),
            format="json",
        )

        self.assertEqual(invalid_email.status_code, 400, invalid_email.data)
        self.assertEqual(no_consent.status_code, 400, no_consent.data)
        self.assertEqual(mail.outbox, [])

    def test_returns_unavailable_when_recipient_is_not_configured(self):
        with override_settings(CONTACT_INQUIRY_RECIPIENT=""):
            response = self.client.post(
                "/api/v1/contact/",
                self.payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 503, response.data)
        self.assertEqual(mail.outbox, [])

    @patch(
        "apps.notifications.services.EmailMessage.send",
        side_effect=smtplib.SMTPException("delivery failed"),
    )
    def test_returns_unavailable_when_email_provider_fails(self, _send):
        response = self.client.post(
            "/api/v1/contact/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 503, response.data)
        self.assertEqual(
            response.data["detail"],
            "Unable to deliver your enquiry right now.",
        )
