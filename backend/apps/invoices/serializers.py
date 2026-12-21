from apps.core.serializers import ReadOnlyModelSerializer
from apps.invoices.models import Invoice, InvoiceItem


class InvoiceSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Invoice
        fields = "__all__"


class InvoiceItemSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = "__all__"
