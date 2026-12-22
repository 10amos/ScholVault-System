from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.audit.models import AuditLog
from apps.schools.models import School, SchoolSettings


class PlatformDashboardApiTests(TestCase):
    def setUp(self):
        self.active_school = School.objects.create(
            name="North School",
            school_code="NORTH",
            city="Lagos",
            state="Lagos",
            email="private@north.test",
            address="Private address",
            status=School.Status.ACTIVE,
        )
        School.objects.create(
            name="South School",
            school_code="SOUTH",
            status=School.Status.INACTIVE,
        )
        School.objects.create(
            name="West School",
            school_code="WEST",
            status=School.Status.SUSPENDED,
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
            school=self.active_school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.client = APIClient()

    def test_platform_dashboard_is_reserved_for_platform_superusers(self):
        response = self.client.get("/api/v1/schools/platform-overview/")
        self.assertEqual(response.status_code, 401)

        school_admin = User.objects.get(email="school-admin@example.test")
        self.client.force_authenticate(school_admin)
        response = self.client.get("/api/v1/schools/platform-overview/")

        self.assertEqual(response.status_code, 403)

    def test_platform_dashboard_returns_aggregates_and_minimal_tenant_data(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.get(
            "/api/v1/schools/platform-overview/?limit=2&offset=0"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["summary"],
            {
                "total_schools": 3,
                "active_schools": 1,
                "inactive_schools": 1,
                "suspended_schools": 1,
            },
        )
        self.assertEqual(response.data["pagination"]["count"], 3)
        self.assertEqual(len(response.data["schools"]), 2)
        self.assertIn("next", response.data["pagination"])
        self.assertNotIn("email", response.data["schools"][0])
        self.assertNotIn("address", response.data["schools"][0])

    def test_platform_search_filters_tenants_without_changing_global_totals(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.get(
            "/api/v1/schools/platform-overview/?limit=25&offset=0&search=North"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["total_schools"], 3)
        self.assertEqual(response.data["pagination"]["count"], 1)
        self.assertEqual(response.data["schools"][0]["school_code"], "NORTH")

    def test_platform_status_filter_uses_school_status_and_rejects_invalid_values(
        self,
    ):
        self.client.force_authenticate(self.superuser)
        response = self.client.get(
            "/api/v1/schools/platform-overview/?limit=25&offset=0&status=inactive"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["total_schools"], 3)
        self.assertEqual(response.data["pagination"]["count"], 1)
        self.assertEqual(response.data["schools"][0]["status"], School.Status.INACTIVE)

        invalid_response = self.client.get(
            "/api/v1/schools/platform-overview/?status=pending_kyc"
        )
        self.assertEqual(invalid_response.status_code, 400)

    def test_only_platform_superusers_can_create_school_tenants(self):
        response = self.client.post(
            "/api/v1/schools/",
            {"name": "New School", "school_code": "NEW"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

        school_admin = User.objects.get(email="school-admin@example.test")
        self.client.force_authenticate(school_admin)
        response = self.client.post(
            "/api/v1/schools/",
            {"name": "New School", "school_code": "NEW"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(School.objects.filter(school_code="NEW").exists())

    def test_platform_school_creation_uses_provisioning_service(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.post(
            "/api/v1/schools/",
            {
                "name": "New School",
                "school_code": " new-school ",
                "email": "office@new-school.test",
                "address": "Private address",
                "city": "Lagos",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        school = School.objects.get(school_code="NEW-SCHOOL")
        settings_record = SchoolSettings.objects.get(school=school)
        audit_event = AuditLog.objects.get(school=school)
        self.assertEqual(school.name, "New School")
        self.assertEqual(school.status, School.Status.ACTIVE)
        self.assertEqual(settings_record.currency, "NGN")
        self.assertEqual(settings_record.timezone, "Africa/Lagos")
        self.assertEqual(audit_event.user, self.superuser)
        self.assertEqual(audit_event.action, AuditLog.Action.CREATE)
        self.assertEqual(response.data["school_code"], "NEW-SCHOOL")
        self.assertNotIn("email", response.data)
        self.assertNotIn("address", response.data)

    def test_platform_school_creation_rejects_duplicate_codes_case_insensitively(
        self,
    ):
        self.client.force_authenticate(self.superuser)
        response = self.client.post(
            "/api/v1/schools/",
            {"name": "Duplicate School", "school_code": "north"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("school_code", response.data)
        self.assertFalse(School.objects.filter(name="Duplicate School").exists())

    def test_platform_school_creation_rejects_malformed_codes(self):
        self.client.force_authenticate(self.superuser)
        response = self.client.post(
            "/api/v1/schools/",
            {"name": "Invalid School", "school_code": "INVALID CODE"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("school_code", response.data)
        self.assertFalse(School.objects.filter(name="Invalid School").exists())
