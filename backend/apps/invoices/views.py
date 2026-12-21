from apps.accounts.models import SchoolMembership
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.invoices.models import Invoice, InvoiceItem
from apps.invoices.serializers import InvoiceItemSerializer, InvoiceSerializer


class InvoiceViewSet(TenantScopedReadOnlyViewSet):
    queryset = Invoice.objects.select_related(
        "school",
        "student",
        "parent",
        "academic_session",
        "term",
    )
    serializer_class = InvoiceSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(parent__user=self.request.user)
        return queryset.none()


class InvoiceItemViewSet(TenantScopedReadOnlyViewSet):
    queryset = InvoiceItem.objects.select_related(
        "school",
        "invoice",
        "fee_category",
    )
    serializer_class = InvoiceItemSerializer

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
