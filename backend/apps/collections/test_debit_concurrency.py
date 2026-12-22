from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.db import close_old_connections, connection
from django.test import TransactionTestCase

from apps.collections.authorization_services import authorize_parent_payment_plan
from apps.collections.debit_services import execute_scheduled_collection
from apps.collections.models import (
    CollectionAttempt,
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
)
from apps.collections.services import (
    create_fee_collection_policy,
    create_parent_payment_plan,
    update_fee_collection_policy,
)
from apps.ledger.models import LedgerJournal
from apps.ledger.services import get_wallet_balance
from apps.payments.models import InvoicePaymentAllocation, WalletInvoicePayment
from apps.payments.test_wallet_invoice_payments import WalletInvoicePaymentFixture


@skipUnless(
    connection.vendor == "postgresql",
    "Collection concurrency requires PostgreSQL row-level locking.",
)
class ConcurrentCollectionExecutionTests(
    WalletInvoicePaymentFixture,
    TransactionTestCase,
):
    reset_sequences = True

    def setUp(self):
        super().setUp()
        policy = create_fee_collection_policy(
            school=self.school,
            actor=self.admin,
            applicable_classes=[],
            name="Concurrent collections",
            description="PostgreSQL idempotency test.",
            academic_session=self.session,
            term=self.term,
            fee_category=self.fee_structure.fee_category,
            collection_start_date=date(2026, 1, 1),
            collection_due_date=date(2026, 12, 31),
            first_collection_date=date(2026, 1, 15),
            collection_frequency=FeeCollectionPolicy.Frequency.MONTHLY,
            allow_partial_collection=False,
            allow_installments=True,
            maximum_retry_attempts=3,
            retry_interval_days=3,
            notification_enabled=False,
        )
        policy = update_fee_collection_policy(
            policy_id=policy.pk,
            school=self.school,
            actor=self.admin,
            values={"status": FeeCollectionPolicy.Status.SCHEDULED},
        )
        policy = update_fee_collection_policy(
            policy_id=policy.pk,
            school=self.school,
            actor=self.admin,
            values={"status": FeeCollectionPolicy.Status.ACTIVE},
        )
        self.plan = create_parent_payment_plan(
            school=self.school,
            actor=self.parent_user,
            invoice_id=self.invoice.pk,
            collection_policy_id=policy.pk,
            frequency=ParentPaymentPlan.Frequency.MONTHLY,
            instalment_count=3,
        )
        self.authorization = authorize_parent_payment_plan(
            payment_plan_id=self.plan.pk,
            school=self.school,
            actor=self.parent_user,
            confirmed=True,
            terms_version="phase6-v1",
        )
        self.deposit()

    @patch("apps.payments.wallet_invoice_services.send_financial_notification.delay")
    def test_same_idempotency_key_concurrent_execution_posts_once(self, _notify):
        instalment_id = self.plan.instalments.get(instalment_number=1).pk
        barrier = Barrier(2)
        key = "concurrent-collection-0001"

        def execute():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                attempt = execute_scheduled_collection(
                    payment_plan_id=self.plan.pk,
                    instalment_id=instalment_id,
                    idempotency_key=key,
                )
                return attempt.pk, attempt.status
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: execute(), range(2)))

        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0][1], CollectionAttempt.Status.SUCCESSFUL)
        self.assertEqual(CollectionAttempt.objects.count(), 1)
        self.assertEqual(WalletInvoicePayment.objects.count(), 1)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 1)
        self.assertEqual(
            LedgerJournal.objects.filter(
                transaction_type=LedgerJournal.TransactionType.FEE_PAYMENT,
            ).count(),
            1,
        )
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("159.84"))
        self.assertEqual(
            PaymentAuthorization.objects.get(
                pk=self.authorization.pk
            ).authorization_status,
            PaymentAuthorization.Status.AUTHORIZED,
        )

    @patch("apps.collections.debit_services.send_financial_notification.delay")
    @patch("apps.payments.wallet_invoice_services.send_financial_notification.delay")
    def test_distinct_attempt_keys_cannot_overdraw_one_instalment(
        self,
        _wallet_notify,
        _failure_notify,
    ):
        instalment_id = self.plan.instalments.get(instalment_number=1).pk
        barrier = Barrier(2)
        keys = ["collection-concurrent-a-0001", "collection-concurrent-b-0001"]

        def execute(key):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                attempt = execute_scheduled_collection(
                    payment_plan_id=self.plan.pk,
                    instalment_id=instalment_id,
                    idempotency_key=key,
                )
                return attempt.status, attempt.failure_reason
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(execute, keys))

        self.assertEqual(
            sum(status == CollectionAttempt.Status.SUCCESSFUL for status, _ in results),
            1,
        )
        self.assertEqual(
            sum(status == CollectionAttempt.Status.FAILED for status, _ in results),
            1,
        )
        self.assertEqual(CollectionAttempt.objects.count(), 2)
        self.assertEqual(WalletInvoicePayment.objects.count(), 1)
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 1)
        self.assertEqual(
            LedgerJournal.objects.filter(
                transaction_type=LedgerJournal.TransactionType.FEE_PAYMENT,
            ).count(),
            1,
        )
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("159.84"))
