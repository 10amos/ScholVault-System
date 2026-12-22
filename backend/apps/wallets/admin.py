from django.contrib import admin

from apps.wallets.models import Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("id", "school", "parent", "currency", "status")
    list_filter = ("school", "currency", "status")
    search_fields = ("parent__user__email", "school__name")
    readonly_fields = (
        "id",
        "school",
        "parent",
        "currency",
        "status",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
