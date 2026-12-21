from apps.accounts.models import SchoolMembership
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.payments.models import InvoicePaymentAllocation
from apps.payments.serializers import InvoicePaymentAllocationSerializer


class InvoicePaymentAllocationViewSet(TenantScopedReadOnlyViewSet):
    queryset = InvoicePaymentAllocation.objects.select_related(
        "school",
        "invoice",
    )
    serializer_class = InvoicePaymentAllocationSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(invoice__parent__user=self.request.user)
        return queryset.none()
