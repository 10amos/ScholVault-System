from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.audit.models import AuditLog
from apps.collections.authorization_services import AUTHORIZATION_TERMS_VERSION
from apps.collections.debit_services import execute_scheduled_collection
from apps.collections.models import (
    CollectionAttempt,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)
from apps.ledger.models import LedgerJournal
from apps.ledger.services import get_wallet_balance
from apps.payments.models import InvoicePaymentAllocation, WalletInvoicePayment
from apps.payments.test_wallet_invoice_payments import WalletInvoicePaymentFixture


class FeeCollectionPolicyTests(WalletInvoicePaymentFixture, TestCase):
    def staff_client(self, user=None):
        client = APIClient()
        client.force_authenticate(user or self.admin)
        client.cookies["scholvault_active_school"] = str(self.school.pk)
        return client

    def payload(self, **overrides):
        payload = {
            "name": "2026 First Term Tuition",
            "description": "Optional tuition collection schedule.",
            "academic_session": str(self.session.pk),
            "term": str(self.term.pk),
            "fee_category": str(self.fee_structure.fee_category_id),
            "applicable_classes": [str(self.class_level.pk)],
            "collection_start_date": "2026-01-01",
            "collection_due_date": "2026-12-31",
            "first_collection_date": "2026-01-15",
            "collection_frequency": "MONTHLY",
            "allow_partial_collection": True,
            "allow_installments": True,
            "maximum_retry_attempts": 3,
            "retry_interval_days": 3,
            "notification_enabled": True,
        }
        payload.update(overrides)
        return payload

    def test_staff_can_create_class_scoped_policy_and_audit_it(self):
        original_invoice_total = self.invoice.total_amount
        response = self.staff_client().post(
            "/api/v1/collections/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "DRAFT")
        self.assertEqual(
            response.data["applicable_classes"],
            [self.class_level.pk],
        )
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.total_amount, original_invoice_total)
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="collections.feecollectionpolicy",
                entity_id=response.data["id"],
                action=AuditLog.Action.CREATE,
                user=self.admin,
            ).exists()
        )

    def test_invalid_window_and_cross_school_period_are_rejected(self):
        invalid_window = self.staff_client().post(
            "/api/v1/collections/",
            self.payload(
                first_collection_date="2027-01-01",
                collection_due_date="2026-12-31",
            ),
            format="json",
        )
        self.assertEqual(invalid_window.status_code, 400)

        other_school = type(self.school).objects.create(
            name="Other Collection School",
            school_code="OTHER-COLLECTION",
        )
        cross_school = self.staff_client().post(
            "/api/v1/collections/",
            self.payload(academic_session=str(other_school.pk)),
            format="json",
        )
        self.assertEqual(cross_school.status_code, 400)

    def test_accountant_can_create_but_parent_cannot_manage_policy(self):
        accountant = User.objects.create_user(
            email="collections-accountant@school.test",
            password="test-password",
        )
        assign_school_role(
            user=accountant,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        )
        accountant_response = self.staff_client(accountant).post(
            "/api/v1/collections/",
            self.payload(),
            format="json",
        )
        parent_response = self.staff_client(self.parent_user).post(
            "/api/v1/collections/",
            self.payload(name="Parent-created policy"),
            format="json",
        )

        self.assertEqual(accountant_response.status_code, 201)
        self.assertEqual(parent_response.status_code, 403)

    def test_scheduling_pausing_and_configuration_immutability(self):
        created = self.staff_client().post(
            "/api/v1/collections/",
            self.payload(),
            format="json",
        )
        policy_url = f"/api/v1/collections/{created.data['id']}/"
        scheduled = self.staff_client().patch(
            policy_url,
            {"status": "SCHEDULED"},
            format="json",
        )
        immutable = self.staff_client().patch(
            policy_url,
            {"name": "Changed after scheduling"},
            format="json",
        )
        paused = self.staff_client().post(
            f"{policy_url}pause/",
            {},
            format="json",
        )

        self.assertEqual(scheduled.status_code, 200, scheduled.data)
        self.assertEqual(immutable.status_code, 400)
        self.assertEqual(paused.status_code, 200, paused.data)
        self.assertEqual(paused.data["status"], "PAUSED")


class ParentPaymentPlanTests(WalletInvoicePaymentFixture, TestCase):
    def staff_client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        client.cookies["scholvault_active_school"] = str(self.school.pk)
        return client

    def available_policy(self, frequency="MONTHLY"):
        response = self.staff_client().post(
            "/api/v1/collections/",
            {
                "name": f"{frequency} collection policy",
                "academic_session": str(self.session.pk),
                "term": str(self.term.pk),
                "fee_category": str(self.fee_structure.fee_category_id),
                "collection_start_date": "2026-01-01",
                "collection_due_date": "2026-12-31",
                "first_collection_date": "2026-01-15",
                "collection_frequency": frequency,
                "allow_partial_collection": True,
                "allow_installments": True,
                "maximum_retry_attempts": 2,
                "retry_interval_days": 3,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        policy_url = f"/api/v1/collections/{response.data['id']}/"
        scheduled = self.staff_client().patch(
            policy_url,
            {"status": "SCHEDULED"},
            format="json",
        )
        self.assertEqual(scheduled.status_code, 200, scheduled.data)
        active = self.staff_client().patch(
            policy_url,
            {"status": "ACTIVE"},
            format="json",
        )
        self.assertEqual(active.status_code, 200, active.data)
        return response.data["id"]

    def create_monthly_plan(self):
        policy_id = self.available_policy()
        response = self.client.post(
            "/api/v1/payment-plans/",
            {
                "invoice_id": str(self.invoice.pk),
                "collection_policy_id": policy_id,
                "frequency": "MONTHLY",
                "instalment_count": 3,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response

    def test_monthly_plan_rounds_residual_into_final_instalment(self):
        policy_id = self.available_policy()
        response = self.client.post(
            "/api/v1/payment-plans/",
            {
                "invoice_id": str(self.invoice.pk),
                "collection_policy_id": policy_id,
                "frequency": "MONTHLY",
                "instalment_count": 3,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        plan = ParentPaymentPlan.objects.get(pk=response.data["id"])
        self.assertEqual(plan.status, ParentPaymentPlan.Status.PENDING)
        self.assertEqual(plan.total_amount, self.invoice.total_amount)
        self.assertEqual(plan.instalments.count(), 3)
        self.assertEqual(
            list(plan.instalments.values_list("amount_due", flat=True)),
            [
                Decimal("40.16"),
                Decimal("40.16"),
                Decimal("40.18"),
            ],
        )
        self.assertEqual(plan.instalments.first().due_date.isoformat(), "2026-01-15")

    def test_custom_plan_requires_dates_and_exact_invoice_total(self):
        policy_id = self.available_policy(frequency="CUSTOM")
        response = self.client.post(
            "/api/v1/payment-plans/",
            {
                "invoice_id": str(self.invoice.pk),
                "collection_policy_id": policy_id,
                "frequency": "CUSTOM",
                "instalments": [
                    {"due_date": "2026-02-01", "amount_due": "60.00"},
                    {"due_date": "2026-03-01", "amount_due": "60.50"},
                ],
            },
            format="json",
        )
        mismatch = self.client.post(
            "/api/v1/payment-plans/",
            {
                "invoice_id": str(self.invoice.pk),
                "collection_policy_id": policy_id,
                "frequency": "CUSTOM",
                "instalments": [
                    {"due_date": "2026-02-01", "amount_due": "60.00"},
                    {"due_date": "2026-03-01", "amount_due": "59.50"},
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(ParentPaymentPlan.objects.count(), 1)

    def test_plan_requires_available_matching_policy_and_own_invoice(self):
        policy_id = self.available_policy(frequency="ONE_TIME")
        mismatch = self.client.post(
            "/api/v1/payment-plans/",
            {
                "invoice_id": str(self.invoice.pk),
                "collection_policy_id": policy_id,
                "frequency": "MONTHLY",
                "instalment_count": 2,
            },
            format="json",
        )

        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(ParentPaymentPlan.objects.count(), 0)

    def test_parent_must_explicitly_accept_current_terms_to_authorize(self):
        plan = self.create_monthly_plan()
        terms = self.client.get(
            f"/api/v1/payment-plans/{plan.data['id']}/authorization-terms/"
        )
        missing_consent = self.client.post(
            f"/api/v1/payment-plans/{plan.data['id']}/authorize/",
            {
                "confirmed": False,
                "terms_version": AUTHORIZATION_TERMS_VERSION,
            },
            format="json",
        )

        self.assertEqual(terms.status_code, 200)
        self.assertEqual(terms.data["terms_version"], AUTHORIZATION_TERMS_VERSION)
        self.assertIn("withdraw this authorization", terms.data["terms"])
        self.assertEqual(len(terms.data["instalments"]), 3)
        self.assertEqual(missing_consent.status_code, 400)
        self.assertEqual(PaymentAuthorization.objects.count(), 0)
        self.assertEqual(
            ParentPaymentPlan.objects.get(pk=plan.data["id"]).status,
            ParentPaymentPlan.Status.PENDING,
        )

    def test_authorization_snapshots_terms_activates_plan_and_is_audited(self):
        plan = self.create_monthly_plan()
        response = self.client.post(
            f"/api/v1/payment-plans/{plan.data['id']}/authorize/",
            {
                "confirmed": True,
                "terms_version": AUTHORIZATION_TERMS_VERSION,
            },
            format="json",
        )
        repeated = self.client.post(
            f"/api/v1/payment-plans/{plan.data['id']}/authorize/",
            {
                "confirmed": True,
                "terms_version": AUTHORIZATION_TERMS_VERSION,
            },
            format="json",
        )
        authorization = PaymentAuthorization.objects.get(pk=response.data["id"])

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(repeated.data["id"], response.data["id"])
        self.assertEqual(
            authorization.authorization_status,
            PaymentAuthorization.Status.AUTHORIZED,
        )
        self.assertEqual(
            authorization.authorized_amount,
            ParentPaymentPlan.objects.get(pk=plan.data["id"]).total_amount,
        )
        self.assertEqual(
            ParentPaymentPlan.objects.get(pk=plan.data["id"]).status,
            ParentPaymentPlan.Status.ACTIVE,
        )
        self.assertEqual(
            authorization.consent_record["confirmed_by_user_id"],
            str(self.parent_user.pk),
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="collections.paymentauthorization",
                entity_id=authorization.pk,
                action=AuditLog.Action.CREATE,
            ).exists()
        )

    def test_withdrawal_is_audited_and_pauses_future_collection_plan(self):
        plan = self.create_monthly_plan()
        authorized = self.client.post(
            f"/api/v1/payment-plans/{plan.data['id']}/authorize/",
            {
                "confirmed": True,
                "terms_version": AUTHORIZATION_TERMS_VERSION,
            },
            format="json",
        )
        withdraw_url = (
            f"/api/v1/payment-authorizations/{authorized.data['id']}/withdraw/"
        )
        response = self.client.post(withdraw_url, {}, format="json")
        repeated = self.client.post(withdraw_url, {}, format="json")
        authorization = PaymentAuthorization.objects.get(pk=authorized.data["id"])

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(repeated.status_code, 200, repeated.data)
        self.assertEqual(
            authorization.authorization_status,
            PaymentAuthorization.Status.WITHDRAWN,
        )
        self.assertIsNotNone(authorization.withdrawn_at)
        self.assertEqual(
            ParentPaymentPlan.objects.get(pk=plan.data["id"]).status,
            ParentPaymentPlan.Status.PAUSED,
        )
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="collections.paymentauthorization",
                entity_id=authorization.pk,
                action=AuditLog.Action.UPDATE,
            ).count(),
            1,
        )

    def authorize_plan(self, plan_id):
        response = self.client.post(
            f"/api/v1/payment-plans/{plan_id}/authorize/",
            {
                "confirmed": True,
                "terms_version": AUTHORIZATION_TERMS_VERSION,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def execute_first_instalment(self, plan_id, key="collection-idem-test-0001"):
        instalment = PaymentInstalment.objects.get(
            payment_plan_id=plan_id,
            instalment_number=1,
        )
        return execute_scheduled_collection(
            payment_plan_id=plan_id,
            instalment_id=instalment.pk,
            idempotency_key=key,
        )

    def test_scheduled_collection_posts_through_wallet_ledger_once(self):
        plan = self.create_monthly_plan()
        self.authorize_plan(plan.data["id"])
        self.deposit()

        attempt = self.execute_first_instalment(plan.data["id"])
        repeated = self.execute_first_instalment(plan.data["id"])
        allocation = InvoicePaymentAllocation.objects.get(
            payment_plan_id=plan.data["id"]
        )

        self.assertEqual(attempt.status, CollectionAttempt.Status.SUCCESSFUL)
        self.assertEqual(repeated.pk, attempt.pk)
        self.assertEqual(WalletInvoicePayment.objects.count(), 1)
        self.assertEqual(
            allocation.wallet_transaction.status, LedgerJournal.Status.POSTED
        )
        self.assertEqual(allocation.wallet_transaction.amount, Decimal("40.16"))
        self.assertEqual(allocation.instalment_id, attempt.instalment_id)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("159.84"))
        refreshed_plan = ParentPaymentPlan.objects.get(pk=plan.data["id"])
        self.assertEqual(refreshed_plan.amount_paid, Decimal("40.16"))
        self.assertEqual(refreshed_plan.outstanding_amount, Decimal("80.34"))

    def test_withdrawn_authorization_prevents_future_debits(self):
        plan = self.create_monthly_plan()
        authorization_id = self.authorize_plan(plan.data["id"])
        self.client.post(
            f"/api/v1/payment-authorizations/{authorization_id}/withdraw/",
            {},
            format="json",
        )

        withdrawn = self.execute_first_instalment(
            plan.data["id"],
            key="collection-withdrawn-test-01",
        )
        self.assertEqual(withdrawn.status, CollectionAttempt.Status.FAILED)
        self.assertEqual(
            withdrawn.failure_reason,
            CollectionAttempt.FailureReason.AUTHORIZATION_WITHDRAWN,
        )
        self.assertEqual(WalletInvoicePayment.objects.count(), 0)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("0.00"))
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 0)

    def test_insufficient_funds_are_traced_without_posting_a_journal(self):
        plan = self.create_monthly_plan()
        self.authorize_plan(plan.data["id"])

        insufficient = self.execute_first_instalment(
            plan.data["id"],
            key="collection-insufficient-test",
        )
        self.assertEqual(insufficient.status, CollectionAttempt.Status.FAILED)
        self.assertEqual(
            insufficient.failure_reason,
            CollectionAttempt.FailureReason.INSUFFICIENT_FUNDS,
        )
        self.assertEqual(InvoicePaymentAllocation.objects.count(), 0)
        self.assertEqual(
            LedgerJournal.objects.filter(transaction_type="FEE_PAYMENT").count(), 0
        )
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("0.00"))

    def test_partial_collection_is_applied_only_when_policy_allows_it(self):
        plan = self.create_monthly_plan()
        self.authorize_plan(plan.data["id"])
        self.deposit(Decimal("10.00"))

        attempt = self.execute_first_instalment(
            plan.data["id"],
            key="collection-partial-test-001",
        )
        instalment = PaymentInstalment.objects.get(pk=attempt.instalment_id)

        self.assertEqual(attempt.status, CollectionAttempt.Status.SUCCESSFUL)
        self.assertEqual(attempt.wallet_payment.amount, Decimal("10.00"))
        self.assertEqual(instalment.amount_paid, Decimal("10.00"))
        self.assertEqual(instalment.status, PaymentInstalment.Status.PARTIALLY_PAID)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("0.00"))
