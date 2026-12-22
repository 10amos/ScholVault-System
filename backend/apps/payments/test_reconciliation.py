from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.payments.models import (
    PaymentIntent,
    ReconciliationItem,
    ReconciliationRun,
)
from apps.payments.reconciliation_services import run_reconciliation
from apps.payments.test_wallet_invoice_payments import WalletInvoicePaymentFixture


class PaymentReconciliationTests(WalletInvoicePaymentFixture, TestCase):
    def create_intent(self, reference, status=PaymentIntent.Status.PENDING):
        return PaymentIntent.objects.create(
            school=self.school,
            parent=self.parent,
            wallet=self.wallet,
            reference=reference,
            provider_reference=f"provider-{reference}",
            idempotency_key=f"key-{reference}",
            amount=Decimal("25.00"),
            status=status,
        )

    def test_run_matches_and_identifies_provider_exceptions(self):
        self.create_intent("RECON-MATCH")
        self.create_intent("RECON-MISSING")
        self.create_intent("RECON-STATUS")
        rows = [
            {
                "reference": "RECON-MATCH",
                "transaction_id": "tx-001",
                "amount": "25.00",
                "currency": "NGN",
                "status": "success",
            },
            {
                "reference": "RECON-MATCH",
                "transaction_id": "tx-001",
                "amount": "25.00",
                "currency": "NGN",
                "status": "success",
            },
            {
                "reference": "PROVIDER-ONLY",
                "transaction_id": "tx-002",
                "amount": "10.00",
                "currency": "NGN",
                "status": "success",
            },
            {
                "reference": "RECON-STATUS",
                "transaction_id": "tx-003",
                "amount": "25.00",
                "currency": "NGN",
                "status": "success",
            },
        ]

        run = run_reconciliation(
            school=self.school,
            start_date=date(2026, 1, 1),
            end_date=date(2027, 12, 31),
            provider_transactions=rows,
            initiated_by=self.admin,
        )

        self.assertEqual(run.status, ReconciliationRun.Status.COMPLETED)
        self.assertEqual(run.total_provider_transactions, 4)
        self.assertEqual(run.total_internal_transactions, 3)
        self.assertEqual(run.matched_transactions, 0)
        self.assertEqual(run.unmatched_transactions, 5)
        self.assertEqual(run.discrepancies, 1)
        self.assertEqual(
            run.items.filter(
                match_status=ReconciliationItem.MatchStatus.DUPLICATE
            ).count(),
            2,
        )
        self.assertEqual(
            run.items.filter(
                match_status=ReconciliationItem.MatchStatus.UNMATCHED_PROVIDER
            ).count(),
            1,
        )
        self.assertEqual(
            run.items.filter(
                match_status=ReconciliationItem.MatchStatus.UNMATCHED_INTERNAL
            ).count(),
            2,
        )

    def test_finance_api_runs_and_audits_item_resolution(self):
        self.create_intent("RECON-API")
        client = APIClient()
        client.force_authenticate(self.admin)
        client.cookies["scholvault_active_school"] = str(self.school.pk)
        response = client.post(
            "/api/v1/finance/reconciliation/run/",
            {
                "start_date": "2026-01-01",
                "end_date": "2027-12-31",
                "provider_transactions": [
                    {
                        "reference": "NOT-INTERNAL",
                        "transaction_id": "provider-404",
                        "amount": "12.00",
                        "currency": "NGN",
                        "status": "success",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        run = ReconciliationRun.objects.get(pk=response.data["id"])
        item = run.items.get(
            match_status=ReconciliationItem.MatchStatus.UNMATCHED_PROVIDER
        )
        self.assertEqual(
            item.match_status, ReconciliationItem.MatchStatus.UNMATCHED_PROVIDER
        )

        resolved = client.post(
            f"/api/v1/finance/reconciliation/items/{item.pk}/resolve/",
            {"resolution_status": "IGNORED", "note": "Confirmed test statement row."},
            format="json",
        )

        self.assertEqual(resolved.status_code, 200)
        self.assertEqual(
            resolved.data["resolution_status"],
            ReconciliationItem.ResolutionStatus.IGNORED,
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="payments.reconciliationitem",
                entity_id=item.pk,
                user=self.admin,
            ).exists()
        )

    def test_parent_cannot_start_or_resolve_reconciliation(self):
        client = APIClient()
        client.force_authenticate(self.parent_user)
        client.cookies["scholvault_active_school"] = str(self.school.pk)

        response = client.post(
            "/api/v1/finance/reconciliation/run/",
            {
                "start_date": "2026-01-01",
                "end_date": "2027-12-31",
                "provider_transactions": [],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(ReconciliationRun.objects.count(), 0)
