from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.payments.models import InvoicePaymentAllocation


@admin.register(InvoicePaymentAllocation)
class InvoicePaymentAllocationAdmin(TenantScopedAdmin):
    list_display = ("reference", "invoice", "school", "amount", "created_at")
    list_filter = ("school", "created_at")
    search_fields = ("reference", "invoice__invoice_number")
    readonly_fields = (
        "id",
        "school",
        "invoice",
        "reference",
        "amount",
        "notes",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
