from rest_framework import serializers

from apps.ledger.models import LedgerEntry, LedgerJournal
from apps.wallets.models import Wallet


class WalletSerializer(serializers.ModelSerializer):
    balance = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        read_only=True,
    )
    available_balance = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = Wallet
        fields = (
            "id",
            "school",
            "parent",
            "currency",
            "status",
            "balance",
            "available_balance",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class LedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = LedgerEntry
        fields = ("id", "side", "amount", "account")
        read_only_fields = fields


class WalletTransactionSerializer(serializers.ModelSerializer):
    entries = LedgerEntrySerializer(many=True, read_only=True)

    class Meta:
        model = LedgerJournal
        fields = (
            "id",
            "reference",
            "transaction_type",
            "amount",
            "currency",
            "description",
            "status",
            "created_at",
            "posted_at",
            "entries",
        )
        read_only_fields = fields
