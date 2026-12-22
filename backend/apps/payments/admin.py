from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.payments.models import (
    InvoicePaymentAllocation,
    PaymentIntent,
    PaymentWebhookEvent,
    ReconciliationItem,
    ReconciliationRun,
    Refund,
)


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


class ReadOnlyPaymentAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.concrete_fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentIntent)
class PaymentIntentAdmin(ReadOnlyPaymentAdmin):
    list_display = (
        "reference",
        "school",
        "parent",
        "provider",
        "amount",
        "currency",
        "status",
        "created_at",
    )
    list_filter = ("school", "provider", "status", "currency")
    search_fields = ("reference", "provider_reference", "parent__user__email")


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(ReadOnlyPaymentAdmin):
    list_display = (
        "provider",
        "event_type",
        "reference",
        "signature_valid",
        "status",
        "received_at",
    )
    list_filter = ("provider", "signature_valid", "status", "received_at")
    search_fields = ("reference", "event_key", "event_type")


@admin.register(Refund)
class RefundAdmin(ReadOnlyPaymentAdmin):
    list_display = (
        "refund_reference",
        "school",
        "parent",
        "amount",
        "currency",
        "status",
        "requested_at",
    )
    list_filter = ("school", "status", "currency", "requested_at")
    search_fields = ("refund_reference", "parent__user__email", "provider_reference")


@admin.register(ReconciliationRun)
class ReconciliationRunAdmin(ReadOnlyPaymentAdmin):
    list_display = (
        "run_reference",
        "school",
        "provider",
        "status",
        "matched_transactions",
        "unmatched_transactions",
        "discrepancies",
        "started_at",
    )
    list_filter = ("school", "provider", "status", "started_at")
    search_fields = ("run_reference",)


@admin.register(ReconciliationItem)
class ReconciliationItemAdmin(ReadOnlyPaymentAdmin):
    list_display = (
        "reconciliation_run",
        "provider_reference",
        "internal_reference",
        "match_status",
        "resolution_status",
    )
    list_filter = ("school", "match_status", "resolution_status")
    search_fields = ("provider_reference", "internal_reference")
