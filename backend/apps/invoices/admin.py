from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.invoices.models import Invoice, InvoiceItem


@admin.register(Invoice)
class InvoiceAdmin(TenantScopedAdmin):
    list_display = (
        "invoice_number",
        "school",
        "student",
        "parent",
        "total_amount",
        "balance_due",
        "status",
        "due_date",
    )
    list_filter = ("school", "status", "academic_session", "term")
    search_fields = (
        "invoice_number",
        "student__admission_number",
        "student__first_name",
        "student__last_name",
        "parent__user__email",
    )
    autocomplete_fields = (
        "school",
        "student",
        "parent",
        "academic_session",
        "term",
    )
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "subtotal",
        "discount",
        "total_amount",
        "amount_paid",
        "balance_due",
        "status",
    )


@admin.register(InvoiceItem)
class InvoiceItemAdmin(TenantScopedAdmin):
    list_display = (
        "invoice",
        "fee_category",
        "description",
        "quantity",
        "unit_amount",
        "total_amount",
    )
    list_filter = ("school", "fee_category")
    search_fields = ("invoice__invoice_number", "description")
    autocomplete_fields = ("school", "invoice", "fee_category")
