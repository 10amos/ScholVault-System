from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.schools.models import School, SchoolSettings
from apps.schools.services import create_school


class PlatformSchoolOnboardApiTests(TestCase):
    url = "/api/v1/schools/onboard/"

    def setUp(self):
        self.client = APIClient()
        self.superuser = User.objects.create_superuser(
            email="platform-onboard@example.test",
            password="test-password",
        )
        self.school_admin = User.objects.create_user(
            email="school-admin-onboard@example.test",
            password="test-password",
        )

    def test_onboarding_requires_a_platform_superuser(self):
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 401)

        self.client.force_authenticate(self.school_admin)
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 403)

    def test_platform_superuser_creates_school_with_default_settings_and_audit(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.post(
            self.url,
            {
                "name": "  New School  ",
                "school_code": "new_school",
                "city": "Lagos",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["name"], "New School")
        self.assertEqual(response.data["school_code"], "NEW_SCHOOL")
        school = School.objects.get(pk=response.data["id"])
        settings = SchoolSettings.objects.get(school=school)
        self.assertEqual(settings.currency, "NGN")
        self.assertEqual(settings.timezone, "Africa/Lagos")
        self.assertTrue(
            AuditLog.objects.filter(
                school=school,
                user=self.superuser,
                action=AuditLog.Action.CREATE,
            ).exists()
        )

    def test_duplicate_or_invalid_school_code_is_rejected(self):
        create_school(name="Existing School", school_code="EXISTING")
        self.client.force_authenticate(self.superuser)

        duplicate = self.client.post(
            self.url,
            {"name": "Another School", "school_code": "existing"},
            format="json",
        )
        invalid = self.client.post(
            self.url,
            {"name": "Invalid School", "school_code": "bad code"},
            format="json",
        )

        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(School.objects.count(), 1)
