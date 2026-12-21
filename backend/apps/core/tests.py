from datetime import date
from decimal import Decimal

from django.contrib import admin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import AcademicSession
from apps.academics.services import create_academic_session, create_class, create_term
from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.audit.models import AuditLog
from apps.fees.services import (
    create_fee_category,
    create_fee_structure,
    revise_fee_structure,
)
from apps.invoices.models import Invoice
from apps.invoices.services import generate_invoice
from apps.parents.models import ParentStudentRelationship
from apps.parents.services import link_parent_to_student, register_parent
from apps.payments.services import allocate_invoice_payment
from apps.schools.models import SchoolSettings
from apps.schools.services import create_school
from apps.students.models import Student, StudentEnrollment
from apps.students.services import enroll_student, register_student


class DatabaseFoundationTests(TestCase):
    def setUp(self):
        self.school = create_school(name="North School", school_code="NORTH")
        self.admin = User.objects.create_user(
            email="admin@north.test",
            password="test-password",
        )
        assign_school_role(
            user=self.admin,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.session = create_academic_session(
            school=self.school,
            name="2026/2027",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.term = create_term(
            school=self.school,
            academic_session=self.session,
            name="FIRST TERM",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 4, 30),
            fee_collection_date=date(2026, 1, 5),
        )
        self.class_level = create_class(
            school=self.school,
            name="Year 1",
            level=1,
        )
        self.student = register_student(
            school=self.school,
            actor=self.admin,
            admission_number="N-001",
            first_name="Ada",
            last_name="Example",
            date_of_birth=date(2018, 5, 10),
        )
        self.enrollment = enroll_student(
            student=self.student,
            academic_session=self.session,
            class_level=self.class_level,
            enrollment_date=date(2026, 1, 5),
            actor=self.admin,
        )
        self.parent_user = User.objects.create_user(
            email="parent@north.test",
            password="test-password",
        )
        self.parent = register_parent(
            user=self.parent_user,
            school=self.school,
            actor=self.admin,
        )
        self.relationship = link_parent_to_student(
            parent=self.parent,
            student=self.student,
            relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
            actor=self.admin,
        )
        self.category = create_fee_category(
            school=self.school,
            actor=self.admin,
            name="Tuition",
        )
        self.fee_structure = create_fee_structure(
            school=self.school,
            actor=self.admin,
            academic_session=self.session,
            term=self.term,
            class_level=self.class_level,
            fee_category=self.category,
            amount=Decimal("120.50"),
            effective_from=date(2026, 1, 1),
        )

    def test_school_creation_creates_settings_and_role_membership(self):
        settings = SchoolSettings.objects.get(school=self.school)
        self.assertEqual(settings.currency, "NGN")
        self.assertTrue(
            self.school.memberships.filter(
                user=self.admin,
                role=SchoolMembership.Role.SCHOOL_ADMIN,
                is_active=True,
            ).exists()
        )

    def test_student_parent_and_academic_records_are_created(self):
        self.assertEqual(self.student.school, self.school)
        self.assertEqual(self.enrollment.academic_session, self.session)
        self.assertEqual(self.term.academic_session, self.session)
        self.assertEqual(self.class_level.school, self.school)
        self.assertEqual(self.relationship.parent, self.parent)

    def test_duplicate_parent_student_link_is_rejected(self):
        with self.assertRaises(ValidationError):
            link_parent_to_student(
                parent=self.parent,
                student=self.student,
                relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
                actor=self.admin,
            )

    def test_non_admin_cannot_assign_school_admin_role_to_self(self):
        with self.assertRaises(PermissionDenied):
            assign_school_role(
                user=self.parent_user,
                school=self.school,
                role=SchoolMembership.Role.SCHOOL_ADMIN,
                actor=self.parent_user,
            )

    def test_database_rejects_cross_school_enrollment(self):
        other_school = create_school(name="South School", school_code="SOUTH")
        other_session = create_academic_session(
            school=other_school,
            name="2026/2027",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                StudentEnrollment.objects.create(
                    school=self.school,
                    student=self.student,
                    academic_session=other_session,
                    class_level=self.class_level,
                    enrollment_date=date(2026, 1, 5),
                )

    def test_school_api_only_returns_member_school(self):
        other_school = create_school(name="South School", school_code="SOUTH")
        other_student = Student.objects.create(
            school=other_school,
            admission_number="S-001",
            first_name="Sam",
            last_name="Example",
            date_of_birth=date(2018, 6, 10),
        )
        client = APIClient()
        client.force_authenticate(self.admin)

        response = client.get("/api/v1/students/")
        school_response = client.get("/api/v1/schools/")
        detail = client.get(f"/api/v1/students/{other_student.pk}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], str(self.student.pk))
        self.assertEqual(school_response.status_code, 200)
        self.assertEqual(len(school_response.data), 1)
        self.assertEqual(school_response.data[0]["id"], str(self.school.pk))
        self.assertEqual(detail.status_code, 404)

    def test_fee_structure_preserves_money_as_decimal(self):
        self.assertIsInstance(self.fee_structure.amount, Decimal)
        self.assertEqual(self.fee_structure.amount, Decimal("120.50"))

    def test_fee_revision_preserves_the_original_price(self):
        revised = revise_fee_structure(
            structure_id=self.fee_structure.pk,
            school=self.school,
            amount=Decimal("130.00"),
            effective_from=date(2026, 3, 1),
            actor=self.admin,
        )
        self.fee_structure.refresh_from_db()

        self.assertEqual(self.fee_structure.amount, Decimal("120.50"))
        self.assertEqual(self.fee_structure.effective_until, date(2026, 2, 28))
        self.assertEqual(revised.amount, Decimal("130.00"))

    def test_invoice_uses_decimal_totals_and_prevents_duplicates(self):
        second_category = create_fee_category(
            school=self.school,
            actor=self.admin,
            name="Books",
        )
        second_structure = create_fee_structure(
            school=self.school,
            actor=self.admin,
            academic_session=self.session,
            term=self.term,
            class_level=self.class_level,
            fee_category=second_category,
            amount=Decimal("50.25"),
            effective_from=date(2026, 1, 1),
        )
        invoice_fields = {
            "school": self.school,
            "student": self.student,
            "parent": self.parent,
            "academic_session": self.session,
            "term": self.term,
            "invoice_number": "N-INV-001",
            "issue_date": date(2026, 1, 15),
            "due_date": date(2026, 2, 15),
            "items": [
                {"fee_structure": self.fee_structure},
                {"fee_structure": second_structure},
            ],
            "discount": Decimal("10.25"),
            "actor": self.admin,
        }

        invoice = generate_invoice(**invoice_fields)

        self.assertEqual(invoice.subtotal, Decimal("170.75"))
        self.assertEqual(invoice.discount, Decimal("10.25"))
        self.assertEqual(invoice.total_amount, Decimal("160.50"))
        self.assertEqual(invoice.balance_due, Decimal("160.50"))
        with self.assertRaises(ValidationError):
            generate_invoice(**invoice_fields)

    def test_payment_allocations_update_balances_and_reject_overpayment(self):
        invoice = generate_invoice(
            school=self.school,
            student=self.student,
            parent=self.parent,
            academic_session=self.session,
            term=self.term,
            invoice_number="N-INV-002",
            issue_date=date(2026, 1, 15),
            due_date=date(2026, 2, 15),
            items=[{"fee_structure": self.fee_structure}],
            actor=self.admin,
        )
        allocate_invoice_payment(
            invoice_id=invoice.pk,
            school=self.school,
            amount=Decimal("20.50"),
            reference="PAY-001",
            actor=self.admin,
        )
        invoice.refresh_from_db()

        self.assertEqual(invoice.amount_paid, Decimal("20.50"))
        self.assertEqual(invoice.balance_due, Decimal("100.00"))
        self.assertEqual(invoice.status, Invoice.Status.PARTIALLY_PAID)
        with self.assertRaises(ValidationError):
            allocate_invoice_payment(
                invoice_id=invoice.pk,
                school=self.school,
                amount=Decimal("100.01"),
                actor=self.admin,
            )

    def test_issued_invoice_details_are_immutable(self):
        invoice = generate_invoice(
            school=self.school,
            student=self.student,
            parent=self.parent,
            academic_session=self.session,
            term=self.term,
            invoice_number="N-INV-003",
            issue_date=date(2026, 1, 15),
            due_date=date(2026, 2, 15),
            items=[{"fee_structure": self.fee_structure}],
            actor=self.admin,
        )
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                Invoice.objects.filter(pk=invoice.pk).update(due_date=date(2026, 2, 16))

    def test_database_rejects_unknown_membership_roles(self):
        user = User.objects.create_user(
            email="unknown-role@north.test",
            password="test-password",
        )
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                SchoolMembership.objects.create(
                    school=self.school,
                    user=user,
                    role="UNRECOGNIZED",
                )

    def test_database_rejects_overlapping_academic_sessions(self):
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AcademicSession.objects.create(
                    school=self.school,
                    name="2026/2028",
                    start_date=date(2026, 6, 1),
                    end_date=date(2027, 5, 31),
                )

    def test_audit_records_cannot_be_modified(self):
        audit = AuditLog.objects.filter(school=self.school).first()
        self.assertIsNotNone(audit)
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                AuditLog.objects.filter(pk=audit.pk).update(entity_type="changed")


class AdminRegistrationTests(TestCase):
    def test_domain_models_are_registered_and_admin_pages_render(self):
        user = User.objects.create_superuser(
            email="root@scholvault.test",
            password="test-password",
        )
        self.client.force_login(user)

        model_admin_urls = [
            "/admin/accounts/user/",
            "/admin/accounts/user/add/",
            "/admin/accounts/schoolmembership/",
            "/admin/schools/school/",
            "/admin/schools/schoolsettings/",
            "/admin/students/student/",
            "/admin/students/studentenrollment/",
            "/admin/parents/parent/",
            "/admin/parents/parentstudentrelationship/",
            "/admin/academics/academicsession/",
            "/admin/academics/term/",
            "/admin/academics/class/",
            "/admin/fees/feecategory/",
            "/admin/fees/feestructure/",
            "/admin/invoices/invoice/",
            "/admin/invoices/invoiceitem/",
            "/admin/payments/invoicepaymentallocation/",
            "/admin/audit/auditlog/",
        ]

        for url in model_admin_urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

        self.assertIn(AuditLog, admin.site._registry)
