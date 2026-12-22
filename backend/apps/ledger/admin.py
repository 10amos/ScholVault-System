from django.contrib import admin

from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal


class ReadOnlyLedgerAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(LedgerAccount)
class LedgerAccountAdmin(ReadOnlyLedgerAdmin):
    list_display = ("code", "school", "kind", "currency")
    list_filter = ("school", "kind", "currency")


@admin.register(LedgerJournal)
class LedgerJournalAdmin(ReadOnlyLedgerAdmin):
    list_display = ("reference", "school", "transaction_type", "amount", "status")
    list_filter = ("school", "transaction_type", "status")
    search_fields = ("reference", "description")


@admin.register(LedgerEntry)
class LedgerEntryAdmin(ReadOnlyLedgerAdmin):
    list_display = ("journal", "account", "side", "amount")
    list_filter = ("side", "account__school")
