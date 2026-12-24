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

    def test_platform_superuser_must_select_school_before_creating_session(self):
        other_school = create_school(name="South School", school_code="SOUTH")
        superuser = User.objects.create_superuser(
            email="platform@scholvault.test",
            password="test-password",
        )
        client = APIClient()
        client.force_authenticate(superuser)

        available_schools = client.get("/api/v1/schools/")
        missing_school = client.post(
            "/api/v1/academics/sessions/",
            {
                "name": "2027/2028",
                "start_date": "2027-01-01",
                "end_date": "2027-12-31",
            },
            format="json",
        )
        select_school = client.post(
            "/api/v1/auth/me/active-school/",
            {"school_id": str(self.school.pk)},
            format="json",
        )
        created_session = client.post(
            "/api/v1/academics/sessions/",
            {
                "name": "2027/2028",
                "start_date": "2027-01-01",
                "end_date": "2027-12-31",
            },
            format="json",
        )

        self.assertEqual(available_schools.status_code, 200)
        self.assertEqual(
            {school["id"] for school in available_schools.data},
            {str(self.school.pk), str(other_school.pk)},
        )
        self.assertEqual(missing_school.status_code, 400)
        self.assertEqual(
            str(missing_school.data["school"]),
            "Select an active school before creating an academic session.",
        )
        self.assertEqual(select_school.status_code, 200)
        self.assertEqual(created_session.status_code, 201)
        self.assertEqual(str(created_session.data["school"]), str(self.school.pk))

    def test_school_profile_and_settings_are_active_school_scoped(self):
        client = APIClient()
        client.force_authenticate(self.admin)

        profile = client.get("/api/v1/schools/profile/")
        empty_profile = client.patch(
            "/api/v1/schools/profile/",
            {},
            format="json",
        )
        empty_settings = client.patch(
            "/api/v1/schools/settings/",
            {},
            format="json",
        )
        updated_profile = client.patch(
            "/api/v1/schools/profile/",
            {"phone_number": "+2348012345678"},
            format="json",
        )
        updated_settings = client.patch(
            "/api/v1/schools/settings/",
            {"invoice_number_prefix": "NORTH", "invoice_due_days": 21},
            format="json",
        )

        self.assertEqual(profile.status_code, 200)
        self.assertEqual(empty_profile.status_code, 400)
        self.assertEqual(empty_settings.status_code, 400)
        self.assertEqual(updated_profile.status_code, 200)
        self.assertEqual(updated_profile.data["phone_number"], "+2348012345678")
        self.assertEqual(updated_settings.status_code, 200)
        self.assertEqual(updated_settings.data["invoice_number_prefix"], "NORTH")
        self.assertEqual(updated_settings.data["invoice_due_days"], 21)

    def test_student_api_registers_and_preserves_transfer_history(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        registration = client.post(
            "/api/v1/students/",
            {
                "first_name": "Musa",
                "last_name": "New",
                "date_of_birth": "2018-03-01",
                "gender": Student.Gender.MALE,
            },
            format="json",
        )
        second_class = create_class(
            school=self.school,
            actor=self.admin,
            name="Year 2",
            level=2,
        )
        transfer = client.post(
            f"/api/v1/students/{registration.data['id']}/transfer/",
            {"class_id": str(second_class.pk), "effective_date": "2026-03-01"},
            format="json",
        )

        self.assertEqual(registration.status_code, 201)
        self.assertTrue(registration.data["admission_number"].startswith("NORTH-"))
        self.assertEqual(transfer.status_code, 400)

        client.post(
            f"/api/v1/students/{registration.data['id']}/enroll/",
            {
                "academic_session_id": str(self.session.pk),
                "class_id": str(self.class_level.pk),
                "enrollment_date": "2026-01-05",
            },
            format="json",
        )
        transfer = client.post(
            f"/api/v1/students/{registration.data['id']}/transfer/",
            {"class_id": str(second_class.pk), "effective_date": "2026-03-01"},
            format="json",
        )

        self.assertEqual(transfer.status_code, 200)
        enrollments = StudentEnrollment.objects.filter(
            student_id=registration.data["id"]
        ).order_by("created_at")
        self.assertEqual(enrollments.count(), 2)
        self.assertEqual(
            list(enrollments.values_list("status", flat=True)),
            [
                StudentEnrollment.Status.COMPLETED,
                StudentEnrollment.Status.ENROLLED,
            ],
        )
        self.assertEqual(enrollments.last().class_level_id, second_class.pk)

    def test_parent_relationship_management_rejects_cross_school_students(self):
        second_parent_user = User.objects.create_user(
            email="second-parent@north.test",
            password="test-password",
        )
        assign_school_role(
            user=second_parent_user,
            school=self.school,
            role=SchoolMembership.Role.PARENT,
            actor=self.admin,
        )
        client = APIClient()
        client.force_authenticate(self.admin)
        parent = client.post(
            "/api/v1/parents/",
            {"user_id": str(second_parent_user.pk), "occupation": "Engineer"},
            format="json",
        )
        self.assertEqual(parent.status_code, 201, parent.data)
        parent_list = client.get("/api/v1/parents/")
        parent_choice = next(
            item for item in parent_list.data if item["id"] == parent.data["id"]
        )
        self.assertEqual(parent_choice["email"], second_parent_user.email)
        self.assertIn("first_name", parent_choice)
        self.assertIn("email_verified", parent_choice)
        link = client.post(
            f"/api/v1/parents/{parent.data['id']}/link-student/",
            {
                "student_id": str(self.student.pk),
                "relationship_type": (
                    ParentStudentRelationship.RelationshipType.GUARDIAN
                ),
                "is_primary_contact": False,
            },
            format="json",
        )
        self.assertEqual(link.status_code, 201, link.data)

        other_school = create_school(name="South School", school_code="SOUTH")
        other_student = Student.objects.create(
            school=other_school,
            admission_number="S-001",
            first_name="Sam",
            last_name="Example",
            date_of_birth=date(2018, 6, 10),
        )
        link = client.post(
            f"/api/v1/parents/{parent.data['id']}/link-student/",
            {
                "student_id": str(other_student.pk),
                "relationship_type": (
                    ParentStudentRelationship.RelationshipType.GUARDIAN
                ),
            },
            format="json",
        )

        self.assertEqual(link.status_code, 404)

    def test_fee_and_academic_write_endpoints_validate_and_scope(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        new_category = client.post(
            "/api/v1/fees/categories/",
            {"name": "Examination", "description": "Exam fees"},
            format="json",
        )
        new_class = client.post(
            "/api/v1/academics/classes/",
            {"name": "Year 3", "level": 3},
            format="json",
        )
        structure = client.post(
            "/api/v1/fees/structures/",
            {
                "academic_session": str(self.session.pk),
                "term": str(self.term.pk),
                "class_level": str(self.class_level.pk),
                "fee_category": new_category.data.get("id"),
                "amount": "4500.25",
                "is_mandatory": True,
                "effective_from": "2026-01-01",
            },
            format="json",
        )

        self.assertEqual(new_category.status_code, 201)
        self.assertEqual(new_class.status_code, 201)
        self.assertEqual(structure.status_code, 201, structure.data)
        self.assertEqual(structure.data["amount"], "4500.25")

    def test_invoice_issue_pdf_and_manual_payment_api(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        create_response = client.post(
            "/api/v1/invoices/",
            {
                "student_id": str(self.student.pk),
                "academic_session_id": str(self.session.pk),
                "term_id": str(self.term.pk),
                "issue_date": "2026-02-01",
                "due_date": "2026-03-01",
                "discount": "20.50",
                "items": [
                    {"fee_structure_id": str(self.fee_structure.pk), "quantity": 2}
                ],
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, 201, create_response.data)
        self.assertEqual(create_response.data["invoice_number"], "INV-2026-000001")
        self.assertEqual(create_response.data["total_amount"], "220.50")
        issue_response = client.post(
            f"/api/v1/invoices/{create_response.data['id']}/issue/",
            {},
            format="json",
        )
        self.assertEqual(issue_response.status_code, 200, issue_response.data)
        detail_response = client.get(f"/api/v1/invoices/{create_response.data['id']}/")
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(len(detail_response.data["items"]), 1)
        pdf_response = client.get(f"/api/v1/invoices/{create_response.data['id']}/pdf/")
        self.assertEqual(pdf_response.status_code, 200)
        self.assertEqual(pdf_response["Content-Type"], "application/pdf")
        self.assertTrue(pdf_response.content.startswith(b"%PDF-1.4"))

        payment = client.post(
            "/api/v1/payments/allocations/",
            {
                "invoice_id": create_response.data["id"],
                "amount": "100.00",
                "reference": "MANUAL-RECEIPT-001",
                "payment_method": "BANK_TRANSFER",
            },
            format="json",
        )
        invoice = Invoice.objects.get(pk=create_response.data["id"])
        self.assertEqual(payment.status_code, 201, payment.data)
        self.assertEqual(invoice.status, Invoice.Status.PARTIALLY_PAID)
        self.assertEqual(invoice.balance_due, Decimal("120.50"))

    def test_bulk_invoice_generation_rolls_back_when_any_student_is_invalid(self):
        unlinked_student = register_student(
            school=self.school,
            actor=self.admin,
            admission_number="N-002",
            first_name="Unlinked",
            last_name="Student",
            date_of_birth=date(2018, 8, 10),
        )
        enroll_student(
            student=unlinked_student,
            academic_session=self.session,
            class_level=self.class_level,
            enrollment_date=date(2026, 1, 5),
            actor=self.admin,
        )
        client = APIClient()
        client.force_authenticate(self.admin)

        response = client.post(
            "/api/v1/invoices/bulk-generate/",
            {
                "academic_session_id": str(self.session.pk),
                "term_id": str(self.term.pk),
                "all_students": True,
                "fee_structure_ids": [str(self.fee_structure.pk)],
                "issue_date": "2026-02-01",
                "due_date": "2026-03-01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Invoice.objects.filter(school=self.school).count(), 0)

    def test_parent_invoice_api_only_returns_invoices_for_linked_students(self):
        other_user = User.objects.create_user(
            email="another-parent@north.test",
            password="test-password",
        )
        other_parent = register_parent(
            user=other_user,
            school=self.school,
            actor=self.admin,
        )
        other_student = register_student(
            school=self.school,
            actor=self.admin,
            admission_number="N-002",
            first_name="Other",
            last_name="Student",
            date_of_birth=date(2018, 8, 10),
        )
        enroll_student(
            student=other_student,
            academic_session=self.session,
            class_level=self.class_level,
            enrollment_date=date(2026, 1, 5),
            actor=self.admin,
        )
        link_parent_to_student(
            parent=other_parent,
            student=other_student,
            relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
            actor=self.admin,
        )
        invoice = generate_invoice(
            school=self.school,
            student=other_student,
            parent=other_parent,
            academic_session=self.session,
            term=self.term,
            invoice_number="N-INV-OTHER",
            issue_date=date(2026, 1, 15),
            due_date=date(2026, 2, 15),
            items=[{"fee_structure": self.fee_structure}],
            actor=self.admin,
        )
        own_invoice = generate_invoice(
            school=self.school,
            student=self.student,
            parent=self.parent,
            academic_session=self.session,
            term=self.term,
            invoice_number="N-INV-OWN",
            issue_date=date(2026, 1, 15),
            due_date=date(2026, 2, 15),
            items=[{"fee_structure": self.fee_structure}],
            actor=self.admin,
        )
        other_payment = allocate_invoice_payment(
            invoice_id=invoice.pk,
            school=self.school,
            amount=Decimal("10.00"),
            reference="OTHER-RECEIPT",
            notes="Private accounting note",
            actor=self.admin,
        )
        own_payment = allocate_invoice_payment(
            invoice_id=own_invoice.pk,
            school=self.school,
            amount=Decimal("10.00"),
            reference="OWN-RECEIPT",
            notes="Internal reconciliation note",
            actor=self.admin,
        )
        client = APIClient()
        client.force_authenticate(self.parent_user)

        response = client.get("/api/v1/invoices/?limit=25")
        detail = client.get(f"/api/v1/invoices/{invoice.pk}/")
        payments = client.get("/api/v1/payments/allocations/?limit=10")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(own_invoice.pk))
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(payments.status_code, 200)
        self.assertEqual(payments.data["count"], 1)
        self.assertEqual(payments.data["results"][0]["id"], str(own_payment.pk))
        self.assertNotIn("notes", payments.data["results"][0])
        self.assertNotIn("recorded_by", payments.data["results"][0])
        self.assertNotEqual(own_payment.pk, other_payment.pk)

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
