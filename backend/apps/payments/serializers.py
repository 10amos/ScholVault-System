from apps.core.serializers import ReadOnlyModelSerializer
from apps.payments.models import InvoicePaymentAllocation


class InvoicePaymentAllocationSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = InvoicePaymentAllocation
        fields = "__all__"
