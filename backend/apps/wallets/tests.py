from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import SchoolMembership, User
from apps.accounts.services import assign_school_role
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.ledger.services import (
    get_school_account,
    get_wallet_account,
    get_wallet_balance,
    post_journal,
    reverse_journal,
)
from apps.parents.services import register_parent
from apps.schools.services import create_school
from apps.wallets.models import Wallet


class WalletLedgerTests(TestCase):
    def setUp(self):
        self.school = create_school(name="Ledger School", school_code="LEDGER")
        self.admin = User.objects.create_user(
            email="ledger-admin@school.test",
            password="test-password",
        )
        assign_school_role(
            user=self.admin,
            school=self.school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        self.parent_user = User.objects.create_user(
            email="ledger-parent@school.test",
            password="test-password",
        )
        self.parent = register_parent(
            user=self.parent_user,
            school=self.school,
            actor=self.admin,
        )
        self.wallet = Wallet.objects.get(school=self.school, parent=self.parent)
        self.wallet_account = get_wallet_account(self.wallet)
        self.gateway_account = get_school_account(
            school=self.school,
            kind=LedgerAccount.Kind.GATEWAY_CLEARING,
        )

    def post_deposit(self, reference="DEP-LEDGER-001", amount=Decimal("125.50")):
        return post_journal(
            school=self.school,
            reference=reference,
            transaction_type=LedgerJournal.TransactionType.DEPOSIT,
            amount=amount,
            currency="NGN",
            description="Verified sandbox deposit",
            wallet=self.wallet,
            parent=self.parent,
            actor=self.admin,
            entries=[
                {
                    "account": self.gateway_account,
                    "side": LedgerEntry.Side.DEBIT,
                    "amount": amount,
                },
                {
                    "account": self.wallet_account,
                    "side": LedgerEntry.Side.CREDIT,
                    "amount": amount,
                },
            ],
        )

    def test_parent_registration_provisions_one_wallet_per_school(self):
        second_school = create_school(
            name="Second Ledger School",
            school_code="LEDGER2",
        )
        second_admin = User.objects.create_user(
            email="second-ledger-admin@school.test",
            password="test-password",
        )
        assign_school_role(
            user=second_admin,
            school=second_school,
            role=SchoolMembership.Role.SCHOOL_ADMIN,
        )
        second_parent = register_parent(
            user=self.parent_user,
            school=second_school,
            actor=second_admin,
        )

        wallets = Wallet.objects.filter(parent__user=self.parent_user)
        self.assertEqual(wallets.count(), 2)
        self.assertEqual(second_parent.school_id, second_school.pk)
        self.assertEqual(wallets.values("school_id").distinct().count(), 2)

    def test_wallet_balance_is_derived_from_balanced_journals(self):
        journal = self.post_deposit()

        self.assertEqual(get_wallet_balance(self.wallet), Decimal("125.50"))
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        self.assertEqual(journal.entries.filter(side="DEBIT").count(), 1)
        self.assertEqual(journal.entries.filter(side="CREDIT").count(), 1)
        self.assertEqual(journal.recorded_by, self.admin)

    def test_duplicate_reference_is_idempotent_and_mismatched_entry_fails(self):
        first = self.post_deposit()
        retry = self.post_deposit()
        self.assertEqual(first.pk, retry.pk)
        self.assertEqual(LedgerJournal.objects.count(), 1)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("125.50"))

        with self.assertRaises(ValidationError):
            post_journal(
                school=self.school,
                reference="UNBALANCED-001",
                transaction_type=LedgerJournal.TransactionType.DEPOSIT,
                amount=Decimal("10.00"),
                currency="NGN",
                description="Invalid journal",
                wallet=self.wallet,
                parent=self.parent,
                entries=[
                    {
                        "account": self.gateway_account,
                        "side": LedgerEntry.Side.DEBIT,
                        "amount": Decimal("10.00"),
                    },
                    {
                        "account": self.wallet_account,
                        "side": LedgerEntry.Side.CREDIT,
                        "amount": Decimal("9.00"),
                    },
                ],
            )
        self.assertFalse(
            LedgerJournal.objects.filter(reference="UNBALANCED-001").exists()
        )

    def test_posted_journals_are_immutable_and_reversed_with_new_entries(self):
        original = self.post_deposit()
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LedgerJournal.objects.filter(pk=original.pk).update(
                    description="Tampered"
                )
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LedgerEntry.objects.filter(journal=original).delete()

        reversal = reverse_journal(
            journal_id=original.pk,
            reference="REV-LEDGER-001",
            description="Reverse erroneous deposit",
            actor=self.admin,
        )
        self.assertEqual(
            reversal.transaction_type,
            LedgerJournal.TransactionType.REVERSAL,
        )
        self.assertEqual(reversal.reversal_of_id, original.pk)
        self.assertEqual(get_wallet_balance(self.wallet), Decimal("0.00"))

    def test_wallet_history_filters_by_reference_type_and_date(self):
        self.post_deposit(reference="FILTER-REF-001")
        client = APIClient()
        client.force_authenticate(self.parent_user)
        client.cookies["scholvault_active_school"] = str(self.school.pk)

        response = client.get(
            f"/api/v1/wallets/{self.wallet.pk}/transactions/",
            {
                "limit": 25,
                "search": "FILTER-REF",
                "transaction_type": "DEPOSIT",
                "date_from": timezone.localdate().isoformat(),
                "date_to": timezone.localdate().isoformat(),
            },
        )
        invalid_filter = client.get(
            f"/api/v1/wallets/{self.wallet.pk}/transactions/",
            {"limit": 25, "transaction_type": "INVALID"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["reference"],
            "FILTER-REF-001",
        )
        self.assertEqual(invalid_filter.status_code, 400)

    def test_parent_cannot_read_other_wallet_and_multi_school_scope_isolated(self):
        other_user = User.objects.create_user(
            email="other-ledger-parent@school.test",
            password="test-password",
        )
        other_parent = register_parent(
            user=other_user,
            school=self.school,
            actor=self.admin,
        )
        other_wallet = Wallet.objects.get(parent=other_parent)
        client = APIClient()
        client.force_authenticate(self.parent_user)
        client.cookies["scholvault_active_school"] = str(self.school.pk)

        response = client.get("/api/v1/wallets/?limit=25")
        denied = client.get(f"/api/v1/wallets/{other_wallet.pk}/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(self.wallet.pk))
        self.assertEqual(denied.status_code, 404)
