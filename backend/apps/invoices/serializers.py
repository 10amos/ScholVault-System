from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.invoices.models import Invoice, InvoiceItem


class InvoiceItemSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = "__all__"


class InvoiceSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Invoice
        fields = "__all__"


class InvoiceDetailSerializer(InvoiceSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = "__all__"


class InvoiceLineInputSerializer(serializers.Serializer):
    fee_structure_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class InvoiceCreateSerializer(serializers.Serializer):
    student_id = serializers.UUIDField()
    parent_id = serializers.UUIDField(required=False)
    academic_session_id = serializers.UUIDField()
    term_id = serializers.UUIDField()
    invoice_number = serializers.CharField(max_length=48, required=False)
    issue_date = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False)
    discount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        default="0.00",
    )
    items = InvoiceLineInputSerializer(many=True, allow_empty=False)


class InvoiceUpdateSerializer(serializers.Serializer):
    due_date = serializers.DateField(required=False)
    discount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
    )


class BulkInvoiceCreateSerializer(serializers.Serializer):
    academic_session_id = serializers.UUIDField()
    term_id = serializers.UUIDField()
    class_id = serializers.UUIDField(required=False)
    student_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        allow_empty=False,
    )
    all_students = serializers.BooleanField(default=False)
    issue_date = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False)
    discount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        default="0.00",
    )
    fee_structure_ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
    )

    def validate(self, attrs):
        if (
            not attrs.get("all_students")
            and not attrs.get("class_id")
            and not attrs.get("student_ids")
        ):
            raise serializers.ValidationError(
                "Provide student_ids, class_id, or set all_students."
            )
        scopes = sum(
            bool(attrs.get(field))
            for field in ("all_students", "class_id", "student_ids")
        )
        if scopes != 1:
            raise serializers.ValidationError(
                "Select exactly one invoice generation scope."
            )
        return attrs
