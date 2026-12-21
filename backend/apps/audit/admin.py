from django.contrib import admin

from apps.audit.models import AuditLog
from apps.core.admin import TenantScopedAdmin


@admin.register(AuditLog)
class AuditLogAdmin(TenantScopedAdmin):
    list_display = (
        "created_at",
        "school",
        "user",
        "action",
        "entity_type",
        "entity_id",
    )
    list_filter = ("school", "action", "entity_type", "created_at")
    search_fields = ("entity_type", "entity_id", "user__email")
    readonly_fields = (
        "id",
        "school",
        "user",
        "action",
        "entity_type",
        "entity_id",
        "previous_values",
        "new_values",
        "ip_address",
        "user_agent",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
