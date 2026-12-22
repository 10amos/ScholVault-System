from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.collections.authorization_services import (
    AUTHORIZATION_TERMS_VERSION,
    authorize_parent_payment_plan,
)
from apps.collections.debit_services import execute_scheduled_collection
from apps.collections.models import (
    CollectionAttempt,
    FeeCollectionPolicy,
    ParentPaymentPlan,
)
from apps.collections.services import (
    create_fee_collection_policy,
    create_parent_payment_plan,
    update_fee_collection_policy,
)
from apps.payments.test_wallet_invoice_payments import WalletInvoicePaymentFixture


class CollectionDashboardApiTests(WalletInvoicePaymentFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.accountant = User.objects.create_user(
            email="dashboard-accountant@school.test",
            password="StrongPassword123!",
            first_name="Ada",
            last_name="Accountant",
        )
        assign_school_role(
            user=self.accountant,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        )
        self.policy = create_fee_collection_policy(
            school=self.school,
            actor=self.admin,
            name="2026 Tuition Policy",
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
            maximum_retry_attempts=3,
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

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        client.cookies["scholvault_active_school"] = str(self.school.pk)
        return client

    def test_parent_can_list_active_policies_and_view_dashboard_and_attempts(self):
        # Draft policy is hidden from parents
        create_fee_collection_policy(
            school=self.school,
            actor=self.admin,
            name="Draft Hidden Policy",
            academic_session=self.session,
            term=self.term,
            fee_category=self.fee_structure.fee_category,
            applicable_classes=[self.class_level],
            collection_start_date=date(2026, 1, 1),
            collection_due_date=date(2026, 12, 31),
            first_collection_date=date(2026, 1, 15),
            collection_frequency=FeeCollectionPolicy.Frequency.CUSTOM,
        )

        parent_client = self._client(self.parent_user)
        policies_response = parent_client.get("/api/v1/collections/")
        self.assertEqual(policies_response.status_code, 200)
        self.assertEqual(len(policies_response.data), 1)
        self.assertEqual(policies_response.data[0]["name"], "2026 Tuition Policy")

        plan = create_parent_payment_plan(
            school=self.school,
            actor=self.parent_user,
            invoice_id=self.invoice.pk,
            collection_policy_id=self.policy.pk,
            frequency=ParentPaymentPlan.Frequency.CUSTOM,
            custom_schedule=[
                {"due_date": date(2026, 1, 15), "amount_due": Decimal("120.50")},
            ],
        )
        authorize_parent_payment_plan(
            payment_plan_id=plan.pk,
            school=self.school,
            actor=self.parent_user,
            confirmed=True,
            terms_version=AUTHORIZATION_TERMS_VERSION,
        )
        self.deposit()
        instalment = plan.instalments.get()
        execute_scheduled_collection(
            payment_plan_id=plan.pk,
            instalment_id=instalment.pk,
            idempotency_key="dashboard-attempt-0001",
        )

        dashboard_response = parent_client.get("/api/v1/payment-plans/dashboard/")
        self.assertEqual(dashboard_response.status_code, 200, dashboard_response.data)
        self.assertEqual(dashboard_response.data["plans"]["completed"], 1)
        self.assertEqual(
            dashboard_response.data["plans"]["total_paid_amount"],
            "120.50",
        )
        self.assertEqual(len(dashboard_response.data["recent_attempts"]), 1)
        self.assertIsNotNone(dashboard_response.data["wallet"])

        attempts_response = parent_client.get("/api/v1/collection-attempts/")
        self.assertEqual(attempts_response.status_code, 200)
        self.assertEqual(len(attempts_response.data), 1)
        self.assertEqual(
            attempts_response.data[0]["status"],
            CollectionAttempt.Status.SUCCESSFUL,
        )

        # Other parent cannot see this parent's attempts or dashboard data
        other_parent_user = User.objects.create_user(
            email="other-dashboard-parent@school.test",
            password="StrongPassword123!",
        )
        assign_school_role(
            user=other_parent_user,
            school=self.school,
            role=SchoolMembership.Role.PARENT,
        )
        other_client = self._client(other_parent_user)
        other_attempts = other_client.get("/api/v1/collection-attempts/")
        self.assertEqual(other_attempts.status_code, 200)
        self.assertEqual(len(other_attempts.data), 0)

    def test_admin_and_accountant_can_access_school_collections_dashboard(self):
        plan = create_parent_payment_plan(
            school=self.school,
            actor=self.parent_user,
            invoice_id=self.invoice.pk,
            collection_policy_id=self.policy.pk,
            frequency=ParentPaymentPlan.Frequency.CUSTOM,
            custom_schedule=[
                {"due_date": date(2026, 1, 15), "amount_due": Decimal("120.50")},
            ],
        )
        authorize_parent_payment_plan(
            payment_plan_id=plan.pk,
            school=self.school,
            actor=self.parent_user,
            confirmed=True,
            terms_version=AUTHORIZATION_TERMS_VERSION,
        )
        instalment = plan.instalments.get()
        # Insufficient funds failure
        execute_scheduled_collection(
            payment_plan_id=plan.pk,
            instalment_id=instalment.pk,
            idempotency_key="dashboard-attempt-fail-1",
        )

        for staff in (self.admin, self.accountant):
            response = self._client(staff).get("/api/v1/collections/dashboard/")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["policies"]["active"], 1)
            self.assertEqual(response.data["plans"]["active"], 1)
            self.assertEqual(response.data["attempts"]["failed"], 1)
            self.assertEqual(
                response.data["attempts"]["failed_by_reason"][0]["failure_reason"],
                CollectionAttempt.FailureReason.INSUFFICIENT_FUNDS,
            )

        # Parent cannot access school/accountant collections dashboard
        parent_denied = self._client(self.parent_user).get(
            "/api/v1/collections/dashboard/"
        )
        self.assertEqual(parent_denied.status_code, 403)
