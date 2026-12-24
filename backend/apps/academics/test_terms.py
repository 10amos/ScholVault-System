from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Term
from apps.academics.services import create_academic_session
from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.schools.services import create_school


class AcademicTermCreateApiTests(TestCase):
    def setUp(self):
        self.school = create_school(name="North School", school_code="TERM-NORTH")
        self.other_school = create_school(
            name="South School",
            school_code="TERM-SOUTH",
        )
        self.admin = User.objects.create_user(
            email="term-admin@example.test",
            password="test-password",
        )
        assign_school_role(
            user=self.admin,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.session = self.create_session(self.school, "2026/2027")
        self.other_session = self.create_session(self.other_school, "2026/2027")
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    @staticmethod
    def create_session(school, name):
        return create_academic_session(
            school=school,
            name=name,
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
        )

    def term_payload(self, **overrides):
        return {
            "academic_session": str(self.session.pk),
            "name": "First term",
            "start_date": "2026-09-01",
            "end_date": "2026-12-18",
            **overrides,
        }

    def test_creates_term_with_the_selected_session(self):
        response = self.client.post(
            "/api/v1/academics/terms/",
            self.term_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["academic_session"], self.session.pk)
        self.assertEqual(response.data["academic_session_name"], self.session.name)
        self.assertEqual(
            Term.objects.get(pk=response.data["id"]).academic_session,
            self.session,
        )

    def test_rejects_missing_or_cross_school_session_ids(self):
        missing_session = self.client.post(
            "/api/v1/academics/terms/",
            self.term_payload(academic_session=""),
            format="json",
        )
        cross_school_session = self.client.post(
            "/api/v1/academics/terms/",
            self.term_payload(academic_session=str(self.other_session.pk)),
            format="json",
        )

        self.assertEqual(missing_session.status_code, 400)
        self.assertIn("academic_session", missing_session.data)
        self.assertEqual(cross_school_session.status_code, 400)
        self.assertIn("academic_session", cross_school_session.data)
        self.assertEqual(Term.objects.count(), 0)
