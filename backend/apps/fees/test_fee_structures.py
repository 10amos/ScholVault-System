from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.services import (
    create_academic_session,
    create_class,
    create_term,
)
from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.fees.models import FeeStructure
from apps.fees.services import create_fee_category
from apps.schools.services import create_school


class FeeStructureCreateApiTests(TestCase):
    def setUp(self):
        self.school = create_school(name="North School", school_code="FEE-NORTH")
        self.other_school = create_school(
            name="South School",
            school_code="FEE-SOUTH",
        )
        self.admin = User.objects.create_user(
            email="fee-structure-admin@example.test",
            password="test-password",
        )
        assign_school_role(
            user=self.admin,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.session = self.create_session(self.school, "2026/2027")
        self.term = self.make_term(self.school, self.session, "First term")
        self.class_level = create_class(
            school=self.school,
            name="Year 1",
            level=1,
        )
        self.category = create_fee_category(school=self.school, name="Tuition")
        self.other_session = self.create_session(self.other_school, "2026/2027")
        self.other_term = self.make_term(
            self.other_school,
            self.other_session,
            "First term",
        )
        self.other_class = create_class(
            school=self.other_school,
            name="Year 1",
            level=1,
        )
        self.other_category = create_fee_category(
            school=self.other_school,
            name="Tuition",
        )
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

    @staticmethod
    def make_term(school, session, name):
        return create_term(
            school=school,
            academic_session=session,
            name=name,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 18),
        )

    def payload(self):
        return {
            "academic_session": str(self.session.pk),
            "term": str(self.term.pk),
            "class_level": str(self.class_level.pk),
            "fee_category": str(self.category.pk),
            "amount": "12500.75",
            "effective_from": "2026-09-01",
        }

    def test_creates_structure_with_decimal_amount_and_related_names(self):
        response = self.client.post(
            "/api/v1/fees/structures/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["amount"], "12500.75")
        self.assertEqual(response.data["academic_session_name"], self.session.name)
        self.assertEqual(response.data["term_name"], self.term.name)
        self.assertEqual(response.data["class_level_name"], self.class_level.name)
        self.assertEqual(response.data["fee_category_name"], self.category.name)

    def test_rejects_foreign_school_ids_for_each_related_record(self):
        foreign_ids = {
            "academic_session": self.other_session.pk,
            "term": self.other_term.pk,
            "class_level": self.other_class.pk,
            "fee_category": self.other_category.pk,
        }

        for field, foreign_id in foreign_ids.items():
            with self.subTest(field=field):
                response = self.client.post(
                    "/api/v1/fees/structures/",
                    {**self.payload(), field: str(foreign_id)},
                    format="json",
                )

                self.assertEqual(response.status_code, 400, response.data)

        self.assertEqual(FeeStructure.objects.count(), 0)
