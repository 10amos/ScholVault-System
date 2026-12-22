from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.collections.authorization_services import (
    AUTHORIZATION_TERMS_VERSION,
    authorize_parent_payment_plan,
)
from apps.collections.models import (
    CollectionAttempt,
    CollectionNotification,
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)
from apps.collections.scheduler_services import (
    generate_collection_summary,
    identify_due_instalments,
    identify_due_payment_plans,
    mark_overdue_invoices,
    notify_upcoming_collections,
    recover_stale_collection_attempts,
    retry_failed_collections,
    update_payment_plan_status,
)
from apps.collections.services import (
    create_fee_collection_policy,
    create_parent_payment_plan,
    pause_fee_collection_policy,
    resume_fee_collection_policy,
    update_fee_collection_policy,
)
from apps.collections.tasks import (
    deliver_collection_notification,
    detect_stale_collection_attempts,
    execute_collection_attempt,
    generate_collection_summary as generate_collection_summary_task,
    identify_due_instalments as identify_due_instalments_task,
    identify_due_payment_plans as identify_due_payment_plans_task,
    mark_overdue_invoices as mark_overdue_invoices_task,
    notify_upcoming_collections as notify_upcoming_collections_task,
    retry_failed_collections as retry_failed_collections_task,
    update_payment_plan_status as update_payment_plan_status_task,
)
from apps.invoices.models import Invoice
from apps.payments.test_wallet_invoice_payments import WalletInvoicePaymentFixture
from config.celery import app as celery_app


class CollectionSchedulerTests(WalletInvoicePaymentFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.policy = create_fee_collection_policy(
            school=self.school,
            actor=self.admin,
            name="2026 Tuition Collection",
            academic_session=self.session,
            term=self.term,
            fee_category=self.fee_structure.fee_category,
            applicable_classes=[self.class_level],
            collection_start_date=date(2026, 1, 1),
            collection_due_date=date(2026, 12, 31),
            first_collection_date=date(2026, 1, 15),
            collection_frequency=FeeCollectionPolicy.Frequency.CUSTOM,
            allow_partial_collection=True,
            allow_installments=True,
            maximum_retry_attempts=2,
            retry_interval_days=3,
            notification_enabled=True,
        )
        self.policy = update_fee_collection_policy(
            policy_id=self.policy.pk,
            school=self.school,
            actor=self.admin,
            values={"status": FeeCollectionPolicy.Status.SCHEDULED},
        )
        self.policy = update_fee_collection_policy(
            policy_id=self.policy.pk,
            school=self.school,
            actor=self.admin,
            values={"status": FeeCollectionPolicy.Status.ACTIVE},
        )

    def _create_authorized_plan(self, *, due_date=None):
        due_date = due_date or date(2026, 1, 15)
        plan = create_parent_payment_plan(
            school=self.school,
            actor=self.parent_user,
            invoice_id=self.invoice.pk,
            collection_policy_id=self.policy.pk,
            frequency=ParentPaymentPlan.Frequency.CUSTOM,
            custom_schedule=[
                {"due_date": due_date, "amount_due": Decimal("120.50")},
            ],
        )
        authorize_parent_payment_plan(
            payment_plan_id=plan.pk,
            school=self.school,
            actor=self.parent_user,
            confirmed=True,
            terms_version=AUTHORIZATION_TERMS_VERSION,
        )
        plan.refresh_from_db()
        return plan

    def test_celery_beat_schedule_registers_all_collection_tasks(self):
        expected_tasks = {
            "identify-due-collection-plans": "apps.collections.tasks.identify_due_payment_plans",
            "retry-failed-collections": "apps.collections.tasks.retry_failed_collections",
            "mark-overdue-collection-invoices": "apps.collections.tasks.mark_overdue_invoices",
            "update-collection-plan-status": "apps.collections.tasks.update_payment_plan_status",
            "notify-upcoming-collections": "apps.collections.tasks.notify_upcoming_collections",
            "detect-stale-collection-attempts": "apps.collections.tasks.detect_stale_collection_attempts",
            "generate-daily-collection-summary": "apps.collections.tasks.generate_collection_summary",
        }
        for key, task_name in expected_tasks.items():
            self.assertIn(key, celery_app.conf.beat_schedule)
            self.assertEqual(celery_app.conf.beat_schedule[key]["task"], task_name)
            self.assertIn(task_name, celery_app.tasks)

    def test_identify_due_plans_and_instalments_dispatch_once_with_idempotency(self):
        plan = self._create_authorized_plan(due_date=date(2026, 1, 15))
        instalment = plan.instalments.get()

        with patch("apps.collections.tasks.identify_due_instalments.delay") as mock_scan:
            count = identify_due_payment_plans_task()
        self.assertEqual(count, 1)
        mock_scan.assert_called_once_with(str(plan.pk))

        with patch("apps.collections.tasks.execute_collection_attempt.delay") as mock_exec:
            dispatched = identify_due_instalments_task(str(plan.pk))
        self.assertEqual(dispatched, 1)
        mock_exec.assert_called_once_with(
            str(plan.pk),
            str(instalment.pk),
            f"collection:{instalment.pk}:1",
        )

    def test_retry_failed_collections_respects_interval_policy_and_max_attempts(self):
        plan = self._create_authorized_plan(due_date=date(2026, 1, 15))
        instalment = plan.instalments.get()
        lagos = ZoneInfo("Africa/Lagos")
        attempt_time = datetime(2026, 1, 15, 8, 0, tzinfo=lagos)
        attempt = CollectionAttempt.objects.create(
            school=self.school,
            parent=self.parent,
            student=self.student,
            invoice=self.invoice,
            wallet=self.wallet,
            payment_plan=plan,
            instalment=instalment,
            attempt_reference="COL-RETRY-1",
            idempotency_key="retry-key-0001",
            amount=Decimal("120.50"),
            currency="NGN",
            status=CollectionAttempt.Status.FAILED,
            failure_reason=CollectionAttempt.FailureReason.INSUFFICIENT_FUNDS,
            attempt_number=1,
            scheduled_for=attempt_time,
            attempted_at=attempt_time,
            completed_at=attempt_time,
        )

        # Before retry_interval_days (3 days), nothing is retried
        with patch("apps.collections.tasks.execute_collection_attempt.delay") as mock_exec:
            self.assertEqual(
                retry_failed_collections(moment=attempt_time + timedelta(days=2)),
                0,
            )
            mock_exec.assert_not_called()

        # If policy is paused, retry is skipped
        pause_fee_collection_policy(
            policy_id=self.policy.pk,
            school=self.school,
            actor=self.admin,
        )
        with patch("apps.collections.tasks.execute_collection_attempt.delay") as mock_exec:
            self.assertEqual(
                retry_failed_collections(moment=attempt_time + timedelta(days=3)),
                0,
            )
            mock_exec.assert_not_called()

        resume_fee_collection_policy(
            policy_id=self.policy.pk,
            school=self.school,
            actor=self.admin,
        )

        # On day +3 with active policy & authorization, retry #2 is queued
        with patch("apps.collections.tasks.execute_collection_attempt.delay") as mock_exec:
            self.assertEqual(
                retry_failed_collections(moment=attempt_time + timedelta(days=3)),
                1,
            )
            mock_exec.assert_called_once()
            args = mock_exec.call_args[0]
            self.assertEqual(args[0], str(plan.pk))
            self.assertEqual(args[1], str(instalment.pk))
            self.assertEqual(args[2], f"collection:{instalment.pk}:2")

        # Exhausted attempts (attempt_number == maximum_retry_attempts + 1 = 3) default the plan
        CollectionAttempt.objects.create(
            school=self.school,
            parent=self.parent,
            student=self.student,
            invoice=self.invoice,
            wallet=self.wallet,
            payment_plan=plan,
            instalment=instalment,
            attempt_reference="COL-RETRY-3",
            idempotency_key="retry-key-0003",
            amount=Decimal("120.50"),
            currency="NGN",
            status=CollectionAttempt.Status.FAILED,
            failure_reason=CollectionAttempt.FailureReason.INSUFFICIENT_FUNDS,
            attempt_number=3,
            scheduled_for=attempt_time,
            attempted_at=attempt_time + timedelta(days=6),
            completed_at=attempt_time + timedelta(days=6),
        )
        self.assertEqual(
            retry_failed_collections(moment=attempt_time + timedelta(days=9)),
            0,
        )
        plan.refresh_from_db()
        instalment.refresh_from_db()
        self.assertEqual(plan.status, ParentPaymentPlan.Status.DEFAULTED)
        self.assertEqual(instalment.status, PaymentInstalment.Status.FAILED)

    def test_mark_overdue_invoices_and_update_plan_status_tasks(self):
        changed = mark_overdue_invoices_task()
        self.assertGreaterEqual(changed, 1)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.Status.OVERDUE)

        plan = self._create_authorized_plan(due_date=date(2026, 1, 15))
        self.deposit()
        result = execute_collection_attempt(
            str(plan.pk),
            str(plan.instalments.get().pk),
            f"collection:{plan.instalments.get().pk}:1",
        )
        self.assertEqual(result["status"], CollectionAttempt.Status.SUCCESSFUL)

        reconciled = update_payment_plan_status_task()
        self.assertEqual(reconciled, 0)
        plan.refresh_from_db()
        self.assertEqual(plan.status, ParentPaymentPlan.Status.COMPLETED)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        COLLECTION_REMINDER_DAYS=3,
    )
    def test_upcoming_notifications_deduplicate_and_deliver(self):
        lagos = ZoneInfo("Africa/Lagos")
        moment = datetime(2026, 1, 13, 9, 0, tzinfo=lagos)
        plan = self._create_authorized_plan(due_date=date(2026, 1, 15))

        with patch("apps.collections.tasks.deliver_collection_notification.delay") as mock_deliver:
            created = notify_upcoming_collections(moment=moment)
            repeated = notify_upcoming_collections(moment=moment)

        self.assertEqual(created, 1)
        self.assertEqual(repeated, 0)
        self.assertEqual(CollectionNotification.objects.count(), 1)
        notification = CollectionNotification.objects.get()
        self.assertEqual(mock_deliver.call_count, 2)

        status = deliver_collection_notification(str(notification.pk))
        self.assertEqual(status, CollectionNotification.Status.SENT)
        self.assertEqual(len(mail.outbox), 1)
        notification.refresh_from_db()
        self.assertEqual(notification.status, CollectionNotification.Status.SENT)
        self.assertIsNotNone(notification.delivered_at)

    def test_recover_stale_attempts_and_generate_daily_summary(self):
        plan = self._create_authorized_plan(due_date=date(2026, 1, 15))
        instalment = plan.instalments.get()
        now = timezone.now()
        stale_attempt = CollectionAttempt.objects.create(
            school=self.school,
            parent=self.parent,
            student=self.student,
            invoice=self.invoice,
            wallet=self.wallet,
            payment_plan=plan,
            instalment=instalment,
            attempt_reference="COL-STALE-1",
            idempotency_key="stale-key-0001",
            amount=Decimal("120.50"),
            currency="NGN",
            status=CollectionAttempt.Status.PROCESSING,
            attempt_number=1,
            scheduled_for=now - timedelta(hours=1),
            attempted_at=now - timedelta(hours=1),
        )
        recovered = detect_stale_collection_attempts()
        self.assertEqual(recovered, 1)
        stale_attempt.refresh_from_db()
        self.assertEqual(stale_attempt.status, CollectionAttempt.Status.FAILED)
        self.assertEqual(
            stale_attempt.failure_reason,
            CollectionAttempt.FailureReason.SYSTEM_ERROR,
        )

        summaries = generate_collection_summary_task()
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["school_id"], str(self.school.pk))
        self.assertEqual(summaries[0]["failed_count"], 1)
        self.assertEqual(summaries[0]["successful_count"], 0)
