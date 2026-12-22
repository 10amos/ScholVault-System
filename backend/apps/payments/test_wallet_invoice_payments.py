import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connection, connections
from django.db.models import Sum
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from apps.academics.services import create_academic_session, create_class, create_term
from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.fees.services import create_fee_category, create_fee_structure
from apps.invoices.models import Invoice
from apps.invoices.services import generate_invoice
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.ledger.services import (
    get_school_account,
    get_wallet_account,
    get_wallet_balance,
    post_journal,
)
from apps.parents.models import ParentStudentRelationship
from apps.parents.services import link_parent_to_student, register_parent
from apps.payments.gateway_services import apply_verified_deposit
from apps.payments.models import (
    InvoicePaymentAllocation,
    PaymentIntent,
    Refund,
    WalletInvoicePayment,
)
from apps.payments.refund_services import (
    approve_refund,
    process_invoice_refund,
    request_invoice_refund,
)
from apps.payments.wallet_invoice_services import pay_invoice_from_wallet
from apps.schools.services import create_school
from apps.students.services import enroll_student, register_student
from apps.wallets.models import Wallet


class WalletInvoicePaymentFixture:
    def setUp(self):
        self.school = create_school(
            name="Wallet Invoice School",
            school_code="WALLETINVOICE",
        )
        self.admin = User.objects.create_user(
            email="wallet-invoice-admin@school.test",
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
            end_date=date(2027, 6, 30),
        )
        self.term = create_term(
            school=self.school,
            academic_session=self.session,
            name="FIRST TERM",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.class_level = create_class(
            school=self.school,
            name="Year 1",
            level=1,
        )
        self.student = register_student(
            school=self.school,
            actor=self.admin,
            admission_number="WIP-001",
            first_name="Ada",
            last_name="Example",
            date_of_birth=date(2018, 5, 10),
        )
        enroll_student(
            student=self.student,
            academic_session=self.session,
            class_level=self.class_level,
            enrollment_date=date(2026, 1, 5),
            actor=self.admin,
        )
        self.parent_user = User.objects.create_user(
            email="wallet-invoice-parent@school.test",
            password="test-password",
        )
        self.parent = register_parent(
            user=self.parent_user,
            school=self.school,
            actor=self.admin,
        )
        assign_school_role(
            user=self.parent_user,
            school=self.school,
            role=SchoolMembership.Role.PARENT,
        )
        link_parent_to_student(
            parent=self.parent,
            student=self.student,
            relationship_type=ParentStudentRelationship.RelationshipType.GUARDIAN,
            actor=self.admin,
        )
        self.wallet = Wallet.objects.get(school=self.school, parent=self.parent)
        category = create_fee_category(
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
            fee_category=category,
            amount=Decimal("120.50"),
            effective_from=date(2026, 1, 1),
        )
        self.invoice = self.create_invoice()
        self.client = APIClient()
        self.client.force_authenticate(self.parent_user)
        self.client.cookies["scholvault_active_school"] = str(self.school.pk)

    def create_invoice(self, *, number="WIP-INV-001", parent=None, student=None):
        return generate_invoice(
            school=self.school,
            student=student or self.student,
            parent=parent or self.parent,
            academic_session=self.session,
            term=self.term,
            invoice_number=number,
            issue_date=date(2026, 1, 15),
            due_date=date(2026, 3, 15),
            items=[{"fee_structure": self.fee_structure}],
            issue=True,
            actor=self.admin,
        )

    def deposit(self, amount=Decimal("200.00")):
        gateway_account = get_school_account(
            school=self.school,
            kind=LedgerAccount.Kind.GATEWAY_CLEARING,
        )
        wallet_account = get_wallet_account(self.wallet)
        return post_journal(
            school=self.school,
            reference=f"SEED-{self.invoice.pk}-{uuid.uuid4().hex}",
            transaction_type=LedgerJournal.TransactionType.DEPOSIT,
            amount=amount,
            currency="NGN",
            description="Test wallet funding",
            entries=[
                {
                    "account": gateway_account,
                    "side": LedgerEntry.Side.DEBIT,
                    "amount": amount,
                },
                {
                    "account": wallet_account,
                    "side": LedgerEntry.Side.CREDIT,
                    "amount": amount,
                },
            ],
            wallet=self.wallet,
            parent=self.parent,
            actor=self.admin,
        )

    def pay(self, amount, key="wallet-invoice-idem-001"):
        return self.client.post(
            f"/api/v1/invoices/{self.invoice.pk}/pay/",
            {"amount": str(amount)},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )


class WalletInvoicePaymentTests(WalletInvoicePaymentFixture, TestCase):
    def test_partial_payment_is_atomic_balanced_and_idempotent(self):
        self.deposit()

        first = self.pay("40.25")
        repeated = self.pay("40.25")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(first.data["reference"], repeated.data["reference"])
        self.assertEqual(WalletInvoicePayment.objects.count(), 1)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("159.75"))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.amount_paid, Decimal("40.25"))
        self.assertEqual(self.invoice.balance_due, Decimal("80.25"))
        self.assertEqual(self.invoice.status, Invoice.Status.PARTIALLY_PAID)

        journal = LedgerJournal.objects.get(reference=first.data["reference"])
        self.assertEqual(
            journal.transaction_type, LedgerJournal.TransactionType.FEE_PAYMENT
        )
        self.assertEqual(
            journal.entries.filter(side=LedgerEntry.Side.DEBIT).aggregate(
                total=Sum("amount")
            )["total"],
            Decimal("40.25"),
        )
        self.assertEqual(journal.entries.count(), 2)
        self.assertEqual(
            journal.entries.filter(
                account__kind=LedgerAccount.Kind.PARENT_WALLET_LIABILITY,
                side=LedgerEntry.Side.DEBIT,
            ).count(),
            1,
        )
        self.assertEqual(
            journal.entries.filter(
                account__kind=LedgerAccount.Kind.SCHOOL_SETTLEMENT_PAYABLE,
                side=LedgerEntry.Side.CREDIT,
            ).count(),
            1,
        )

    def test_full_payment_and_balance_history_receipt_endpoints(self):
        self.deposit()
        balance_url = f"/api/v1/invoices/{self.invoice.pk}/balance/"
        payments_url = f"/api/v1/invoices/{self.invoice.pk}/payments/"

        before = self.client.get(balance_url)
        self.assertEqual(before.status_code, 200)
        self.assertEqual(before.data["balance_due"], Decimal("120.50"))
        self.assertEqual(self.client.get(payments_url).data, [])

        paid = self.pay("120.50", key="wallet-invoice-idem-full")

        self.assertEqual(paid.status_code, 200)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.PAID)
        self.assertEqual(self.invoice.balance_due, Decimal("0.00"))
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("79.50"))
        history = self.client.get(payments_url)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.data), 1)
        receipt = self.client.get(
            f"/api/v1/invoices/{self.invoice.pk}/payments/"
            f"{paid.data['allocation_id']}/receipt/"
        )
        self.assertEqual(receipt.status_code, 200)
        self.assertEqual(receipt["Content-Type"], "application/pdf")
        self.assertTrue(receipt.content.startswith(b"%PDF-1.4"))

    def test_insufficient_balance_and_reused_key_do_not_post(self):
        self.deposit(Decimal("10.00"))

        insufficient = self.pay("20.00", key="wallet-invoice-insuff")
        self.assertEqual(insufficient.status_code, 400)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 0)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("10.00"))

        self.deposit(Decimal("50.00"))
        first = self.pay("20.00", key="wallet-invoice-repeat")
        mismatch = self.pay("21.00", key="wallet-invoice-repeat")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("40.00"))

    def test_parent_cannot_pay_an_invoice_assigned_to_another_parent(self):
        other_user = User.objects.create_user(
            email="other-wallet-invoice-parent@school.test",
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
            admission_number="WIP-002",
            first_name="Ben",
            last_name="Example",
            date_of_birth=date(2018, 6, 10),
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
        other_invoice = self.create_invoice(
            number="WIP-INV-002",
            parent=other_parent,
            student=other_student,
        )

        response = self.client.post(
            f"/api/v1/invoices/{other_invoice.pk}/pay/",
            {"amount": "10.00"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="wallet-invoice-denied",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(WalletInvoicePayment.objects.count(), 0)

    def test_service_rejects_wallet_for_a_different_parent(self):
        self.deposit()
        other_user = User.objects.create_user(
            email="second-wallet-owner@school.test",
            password="test-password",
        )
        other_parent = register_parent(
            user=other_user,
            school=self.school,
            actor=self.admin,
        )
        other_wallet = Wallet.objects.get(school=self.school, parent=other_parent)

        with self.assertRaises(PermissionDenied):
            pay_invoice_from_wallet(
                wallet=other_wallet,
                invoice=self.invoice,
                amount=Decimal("10.00"),
                idempotency_key="wallet-invoice-owner-test",
                initiated_by=self.parent_user,
            )

        self.assertEqual(get_wallet_balance(self.wallet), Decimal("200.00"))
        self.assertEqual(WalletInvoicePayment.objects.count(), 0)


class RefundWorkflowTests(WalletInvoicePaymentFixture, TestCase):
    def create_wallet_payment(self):
        self.deposit()
        response = self.pay("50.00", key="wallet-refund-source-payment")
        self.assertEqual(response.status_code, 200)
        return WalletInvoicePayment.objects.get(pk=response.data["id"])

    def test_refund_approval_processing_and_invoice_recalculation(self):
        original = self.create_wallet_payment()
        refund = request_invoice_refund(
            original_payment=original,
            amount=Decimal("40.00"),
            reason="Duplicate invoice payment",
            idempotency_key="wallet-refund-request-001",
            requested_by=self.parent_user,
        )
        repeated = request_invoice_refund(
            original_payment=original,
            amount=Decimal("40.00"),
            reason="Duplicate invoice payment",
            idempotency_key="wallet-refund-request-001",
            requested_by=self.parent_user,
        )
        self.assertEqual(refund.pk, repeated.pk)
        self.assertEqual(refund.status, Refund.Status.PENDING_APPROVAL)
        with self.assertRaises(ValidationError):
            request_invoice_refund(
                original_payment=original,
                amount=Decimal("10.01"),
                reason="Over requested refundable balance",
                idempotency_key="wallet-refund-request-002",
                requested_by=self.parent_user,
            )
        with self.assertRaises(ValidationError):
            approve_refund(
                refund_id=refund.pk,
                school=self.school,
                approved_by=self.parent_user,
            )

        approved = approve_refund(
            refund_id=refund.pk,
            school=self.school,
            approved_by=self.admin,
        )
        processed = process_invoice_refund(
            refund_id=approved.pk,
            school=self.school,
            processed_by=self.admin,
        )
        retried = process_invoice_refund(
            refund_id=approved.pk,
            school=self.school,
            processed_by=self.admin,
        )

        self.assertEqual(processed.pk, retried.pk)
        self.assertEqual(processed.status, Refund.Status.SUCCESSFUL)
        self.assertEqual(
            LedgerJournal.objects.filter(reference=processed.refund_reference).count(),
            1,
        )
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("190.00"))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.amount_paid, Decimal("10.00"))
        self.assertEqual(self.invoice.balance_due, Decimal("110.50"))
        self.assertEqual(original.allocation.amount, Decimal("50.00"))
        self.assertEqual(original.journal.status, LedgerJournal.Status.POSTED)

    def test_refund_api_scopes_parent_and_restricts_approval(self):
        original = self.create_wallet_payment()
        created = self.client.post(
            "/api/v1/refunds/",
            {
                "original_payment_id": str(original.pk),
                "amount": "25.00",
                "reason": "Parent refund request",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="wallet-refund-api-key",
        )
        self.assertEqual(created.status_code, 201)
        refund_id = created.data["id"]
        self.assertEqual(len(self.client.get("/api/v1/refunds/").data), 1)
        denied = self.client.post(
            f"/api/v1/refunds/{refund_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

        admin_client = APIClient()
        admin_client.force_authenticate(self.admin)
        admin_client.cookies["scholvault_active_school"] = str(self.school.pk)
        approved = admin_client.post(
            f"/api/v1/refunds/{refund_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(approved.status_code, 200)
        processed = admin_client.post(
            f"/api/v1/refunds/{refund_id}/process/",
            {},
            format="json",
        )
        self.assertEqual(processed.status_code, 200)
        self.assertEqual(processed.data["status"], Refund.Status.SUCCESSFUL)


@skipUnless(connection.vendor == "postgresql", "Concurrency tests require PostgreSQL.")
class ConcurrentFinancialOperationTests(
    WalletInvoicePaymentFixture,
    TransactionTestCase,
):
    reset_sequences = True

    @staticmethod
    def run_concurrently(operation):
        barrier = Barrier(2)

        def run():
            close_old_connections()
            try:
                barrier.wait(timeout=15)
                return operation()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(run) for _ in range(2)]
            return [future.result(timeout=30) for future in futures]

    def test_concurrent_duplicate_deposit_posts_one_journal(self):
        reference = f"CONCURRENT-DEPOSIT-{uuid.uuid4().hex}"
        intent = PaymentIntent.objects.create(
            school=self.school,
            parent=self.parent,
            wallet=self.wallet,
            reference=reference,
            idempotency_key=f"concurrent-deposit-{uuid.uuid4().hex}",
            amount=Decimal("100.00"),
            status=PaymentIntent.Status.PENDING,
        )
        result = {
            "reference": reference,
            "status": "success",
            "amount": 10000,
            "currency": "NGN",
            "transaction_id": 8675309,
        }

        payments = self.run_concurrently(
            lambda: apply_verified_deposit(reference=reference, result=result)
        )

        intent.refresh_from_db()
        self.assertTrue(all(payment.pk == intent.pk for payment in payments))
        self.assertEqual(intent.status, PaymentIntent.Status.SUCCESSFUL)
        self.assertEqual(
            LedgerJournal.objects.filter(
                reference=f"PAYSTACK:{reference}",
                status=LedgerJournal.Status.POSTED,
            ).count(),
            1,
        )
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("100.00"))

    def test_concurrent_same_key_invoice_payment_is_posted_once(self):
        self.deposit()

        payments = self.run_concurrently(
            lambda: pay_invoice_from_wallet(
                wallet=Wallet.objects.get(pk=self.wallet.pk),
                invoice=Invoice.objects.get(pk=self.invoice.pk),
                amount=Decimal("40.00"),
                idempotency_key="parallel-invoice-idempotency-key",
                initiated_by=User.objects.get(pk=self.parent_user.pk),
            )
        )

        self.assertEqual(payments[0].pk, payments[1].pk)
        self.assertEqual(WalletInvoicePayment.objects.count(), 1)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("160.00"))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.amount_paid, Decimal("40.00"))

    def test_concurrent_distinct_payments_cannot_overpay_invoice(self):
        self.deposit()

        def attempt(key):
            try:
                return pay_invoice_from_wallet(
                    wallet=Wallet.objects.get(pk=self.wallet.pk),
                    invoice=Invoice.objects.get(pk=self.invoice.pk),
                    amount=Decimal("80.00"),
                    idempotency_key=key,
                    initiated_by=User.objects.get(pk=self.parent_user.pk),
                )
            except ValidationError as exc:
                return exc

        results = self.run_concurrently(
            lambda: attempt(f"parallel-invoice-{uuid.uuid4().hex}")
        )

        successful = [
            result for result in results if isinstance(result, WalletInvoicePayment)
        ]
        rejected = [result for result in results if isinstance(result, ValidationError)]
        self.assertEqual(len(successful), 1)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(WalletInvoicePayment.objects.count(), 1)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("120.00"))
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.amount_paid, Decimal("80.00"))
        self.assertEqual(self.invoice.balance_due, Decimal("40.50"))

    def test_concurrent_refund_processing_posts_one_refund_journal(self):
        self.deposit()
        payment = pay_invoice_from_wallet(
            wallet=self.wallet,
            invoice=self.invoice,
            amount=Decimal("50.00"),
            idempotency_key="concurrent-refund-source-payment",
            initiated_by=self.parent_user,
        )
        refund = request_invoice_refund(
            original_payment=payment,
            amount=Decimal("25.00"),
            reason="Concurrent processing test",
            idempotency_key="concurrent-refund-request-key",
            requested_by=self.parent_user,
        )
        approve_refund(
            refund_id=refund.pk,
            school=self.school,
            approved_by=self.admin,
        )

        results = self.run_concurrently(
            lambda: process_invoice_refund(
                refund_id=refund.pk,
                school=self.school,
                processed_by=self.admin,
            )
        )

        self.assertEqual(results[0].pk, results[1].pk)
        self.assertEqual(
            Refund.objects.get(pk=refund.pk).status, Refund.Status.SUCCESSFUL
        )
        self.assertEqual(
            LedgerJournal.objects.filter(
                reference=refund.refund_reference,
                transaction_type=LedgerJournal.TransactionType.REFUND,
            ).count(),
            1,
        )
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("175.00"))

    def test_concurrent_refund_requests_cannot_reserve_more_than_paid(self):
        self.deposit()
        payment = pay_invoice_from_wallet(
            wallet=self.wallet,
            invoice=self.invoice,
            amount=Decimal("50.00"),
            idempotency_key="concurrent-refund-limit-source",
            initiated_by=self.parent_user,
        )

        def request_refund(key):
            try:
                return request_invoice_refund(
                    original_payment=payment,
                    amount=Decimal("30.00"),
                    reason="Concurrent refundable amount test",
                    idempotency_key=key,
                    requested_by=User.objects.get(pk=self.parent_user.pk),
                )
            except ValidationError as exc:
                return exc

        results = self.run_concurrently(
            lambda: request_refund(f"concurrent-refund-limit-{uuid.uuid4().hex}")
        )

        created = [result for result in results if isinstance(result, Refund)]
        rejected = [result for result in results if isinstance(result, ValidationError)]
        self.assertEqual(len(created), 1)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(Refund.objects.filter(original_payment=payment).count(), 1)
