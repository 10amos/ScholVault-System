from decimal import Decimal

from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.payments.models import (
    InvoicePaymentAllocation,
    PaymentIntent,
    ReconciliationItem,
    ReconciliationRun,
    Refund,
    WalletInvoicePayment,
)


class InvoicePaymentAllocationSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = InvoicePaymentAllocation
        fields = "__all__"


class ParentPaymentAllocationSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = InvoicePaymentAllocation
        fields = (
            "id",
            "invoice",
            "reference",
            "amount",
            "payment_method",
            "paid_at",
        )


class PaymentAllocationCreateSerializer(serializers.ModelSerializer):
    invoice_id = serializers.UUIDField()

    class Meta:
        model = InvoicePaymentAllocation
        fields = (
            "invoice_id",
            "amount",
            "reference",
            "notes",
            "payment_method",
            "paid_at",
        )
        extra_kwargs = {"paid_at": {"required": False}}


class WalletDepositInitializeSerializer(serializers.Serializer):
    wallet_id = serializers.UUIDField()
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )


class WalletInvoicePaySerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )


class WalletInvoicePaymentSerializer(serializers.ModelSerializer):
    allocation_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = WalletInvoicePayment
        fields = (
            "id",
            "invoice",
            "allocation_id",
            "reference",
            "amount",
            "currency",
            "created_at",
        )
        read_only_fields = fields


class RefundCreateSerializer(serializers.Serializer):
    original_payment_id = serializers.UUIDField()
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    reason = serializers.CharField(max_length=500)


class RefundRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class RefundSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Refund
        fields = (
            "id",
            "school",
            "parent",
            "wallet",
            "original_payment",
            "payment_intent",
            "invoice",
            "journal",
            "refund_reference",
            "amount",
            "currency",
            "reason",
            "status",
            "provider_reference",
            "requested_by",
            "approved_by",
            "requested_at",
            "processed_at",
            "failure_reason",
        )


class ProviderReconciliationRecordSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=100)
    transaction_id = serializers.CharField(
        max_length=100, required=False, allow_blank=True
    )
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    currency = serializers.CharField(max_length=3)
    status = serializers.CharField(max_length=24)


class ReconciliationRunCreateSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(
        choices=PaymentIntent.Provider.choices,
        default=PaymentIntent.Provider.PAYSTACK,
    )
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    provider_transactions = ProviderReconciliationRecordSerializer(
        many=True,
        max_length=10000,
    )

    def validate(self, attrs):
        if attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError(
                {"end_date": "End date must be on or after start date."}
            )
        return attrs


class ReconciliationRunSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = ReconciliationRun
        fields = "__all__"


class ReconciliationItemSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = ReconciliationItem
        fields = "__all__"


class ReconciliationResolutionSerializer(serializers.Serializer):
    resolution_status = serializers.ChoiceField(
        choices=(
            ReconciliationItem.ResolutionStatus.RESOLVED,
            ReconciliationItem.ResolutionStatus.IGNORED,
        )
    )
    note = serializers.CharField(max_length=500)


class PaymentIntentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentIntent
        fields = (
            "id",
            "school",
            "parent",
            "wallet",
            "provider",
            "reference",
            "amount",
            "currency",
            "status",
            "checkout_url",
            "failure_reason",
            "verified_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields
