from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.ledger.services import get_school_account, get_wallet_account
from apps.payments.finance_services import csv_export
from apps.payments.test_wallet_invoice_payments import WalletInvoicePaymentFixture
from apps.schools.services import create_school


class FinanceReportTests(WalletInvoicePaymentFixture, TestCase):
    def finance_client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        client.cookies["scholvault_active_school"] = str(self.school.pk)
        return client

    def test_finance_overview_uses_ledger_and_invoice_records(self):
        self.deposit()
        payment = self.pay("10.00", key="finance-summary-invoice-payment")
        self.assertEqual(payment.status_code, 200)

        response = self.finance_client().get("/api/v1/finance/overview/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_wallet_deposits"], "200.00")
        self.assertEqual(response.data["parent_wallet_liabilities"], "190.00")
        self.assertEqual(response.data["total_invoice_payments"], "10.00")
        self.assertEqual(response.data["total_outstanding_invoices"], "110.50")
        self.assertEqual(response.data["currency"], "NGN")

    def test_csv_export_is_tenant_scoped_and_audited(self):
        self.deposit()

        response = self.finance_client().get(
            "/api/v1/finance/reports/transactions/export/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn(b"reference,transaction_type,amount", response.content)
        self.assertIn(b"200.00", response.content)
        audit = AuditLog.objects.get(entity_type="finance.export")
        self.assertEqual(audit.user, self.admin)
        self.assertEqual(audit.new_values["report_type"], "transactions")
        self.assertEqual(audit.new_values["row_count"], 1)

    def test_csv_export_escapes_formula_values_with_leading_whitespace(self):
        with patch(
            "apps.payments.finance_services.financial_report",
            return_value=[
                {
                    "posted_at": "",
                    "reference": ' =HYPERLINK("https://example.test")',
                    "transaction_type": "DEPOSIT",
                    "amount": "1.00",
                    "currency": "NGN",
                    "status": "POSTED",
                    "description": "test",
                }
            ],
        ):
            contents, _ = csv_export(
                school=self.school,
                report_type="transactions",
                filters={},
                user=self.admin,
            )

        self.assertIn("' =HYPERLINK", contents)

    def test_report_row_limit_returns_a_validation_error(self):
        self.deposit()

        with patch("apps.payments.finance_services.MAX_REPORT_ROWS", 0):
            response = self.finance_client().get(
                "/api/v1/finance/reports/transactions/"
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Narrow the date range", str(response.data))

    def test_parent_cannot_read_financial_reports(self):
        client = APIClient()
        client.force_authenticate(self.parent_user)
        client.cookies["scholvault_active_school"] = str(self.school.pk)

        response = client.get("/api/v1/finance/overview/")

        self.assertEqual(response.status_code, 403)

    def test_summary_filters_cannot_select_another_school(self):
        client = self.finance_client()

        response = client.get(
            "/api/v1/finance/overview/",
            {"school": "00000000-0000-0000-0000-000000000001"},
        )

        self.assertEqual(response.status_code, 400)

    def test_school_admin_adjustment_and_journal_reversal_are_idempotent(self):
        debit_account = get_school_account(
            school=self.school,
            kind=LedgerAccount.Kind.GATEWAY_CLEARING,
        )
        credit_account = get_school_account(
            school=self.school,
            kind=LedgerAccount.Kind.PAYMENT_CHARGES,
        )
        client = self.finance_client()
        adjustment_response = client.post(
            "/api/v1/finance/adjustments/",
            {
                "debit_account_id": str(debit_account.pk),
                "credit_account_id": str(credit_account.pk),
                "amount": "5.00",
                "reason": "Correct test clearing classification",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="finance-adjustment-key-01",
        )

        self.assertEqual(adjustment_response.status_code, 200)
        repeated_adjustment = client.post(
            "/api/v1/finance/adjustments/",
            {
                "debit_account_id": str(debit_account.pk),
                "credit_account_id": str(credit_account.pk),
                "amount": "5.00",
                "reason": "Correct test clearing classification",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="finance-adjustment-key-01",
        )
        self.assertEqual(
            repeated_adjustment.data["id"],
            adjustment_response.data["id"],
        )
        self.assertEqual(
            LedgerJournal.objects.filter(
                reference=adjustment_response.data["reference"]
            ).count(),
            1,
        )
        entries = LedgerEntry.objects.filter(journal_id=adjustment_response.data["id"])
        self.assertEqual(
            sum(
                entries.filter(side=LedgerEntry.Side.DEBIT).values_list(
                    "amount", flat=True
                ),
                Decimal("0.00"),
            ),
            Decimal("5.00"),
        )
        self.assertEqual(
            sum(
                entries.filter(side=LedgerEntry.Side.CREDIT).values_list(
                    "amount", flat=True
                ),
                Decimal("0.00"),
            ),
            Decimal("5.00"),
        )
        reversal_url = (
            f"/api/v1/finance/journals/{adjustment_response.data['id']}/reverse/"
        )
        first_reversal = client.post(
            reversal_url,
            {"reason": "Undo incorrect adjustment"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="journal-reversal-key-001",
        )
        repeated_reversal = client.post(
            reversal_url,
            {"reason": "Undo incorrect adjustment"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="journal-reversal-key-001",
        )

        self.assertEqual(first_reversal.status_code, 200)
        self.assertEqual(repeated_reversal.data["id"], first_reversal.data["id"])
        self.assertEqual(
            LedgerJournal.objects.filter(
                reversal_of_id=adjustment_response.data["id"]
            ).count(),
            1,
        )

    def test_adjustment_rejects_wallet_and_cross_school_accounts(self):
        own_account = get_school_account(
            school=self.school,
            kind=LedgerAccount.Kind.GATEWAY_CLEARING,
        )
        wallet_account = get_wallet_account(self.wallet)
        other_school = create_school(
            name="Other Adjustment School",
            school_code="OTHERADJUSTMENT",
        )
        foreign_account = get_school_account(
            school=other_school,
            kind=LedgerAccount.Kind.GATEWAY_CLEARING,
        )
        client = self.finance_client()

        wallet_response = client.post(
            "/api/v1/finance/adjustments/",
            {
                "debit_account_id": str(wallet_account.pk),
                "credit_account_id": str(own_account.pk),
                "amount": "5.00",
                "reason": "Attempt to adjust wallet liability",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="wallet-adjustment-key-01",
        )
        foreign_response = client.post(
            "/api/v1/finance/adjustments/",
            {
                "debit_account_id": str(foreign_account.pk),
                "credit_account_id": str(own_account.pk),
                "amount": "5.00",
                "reason": "Attempt to use another school's account",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="foreign-adjustment-key-01",
        )

        self.assertEqual(wallet_response.status_code, 400)
        self.assertEqual(foreign_response.status_code, 400)

    def test_non_administrator_cannot_list_or_post_adjustments(self):
        client = APIClient()
        client.force_authenticate(self.parent_user)
        client.cookies["scholvault_active_school"] = str(self.school.pk)

        list_response = client.get("/api/v1/finance/adjustments/")
        post_response = client.post(
            "/api/v1/finance/adjustments/",
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY="unauthorized-adjustment-01",
        )

        self.assertEqual(list_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)

    def test_payment_journals_cannot_be_reversed_without_refund_workflow(self):
        self.deposit()
        deposit_journal = LedgerJournal.objects.get(
            transaction_type=LedgerJournal.TransactionType.DEPOSIT
        )

        response = self.finance_client().post(
            f"/api/v1/finance/journals/{deposit_journal.pk}/reverse/",
            {"reason": "Attempt to bypass deposit refund controls"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="payment-reversal-attempt-01",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(deposit_journal.reversals.exists())
