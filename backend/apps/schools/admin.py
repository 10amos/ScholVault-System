from django.contrib import admin

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log, snapshot
from apps.core.admin import TenantScopedAdmin
from apps.schools.models import School, SchoolSettings


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "school_code", "status", "city", "state", "created_at")
    list_filter = ("status", "state", "country")
    search_fields = ("name", "school_code", "email")
    readonly_fields = ("id", "created_at", "updated_at")

    def get_queryset(self, request):
        return super().get_queryset(request).for_user(request.user)

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True
        memberships = SchoolMembership.objects.filter(
            user=request.user,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ],
        )
        if obj is not None:
            memberships = memberships.filter(school=obj)
        return memberships.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        previous = {}
        if change:
            previous = snapshot(School.objects.get(pk=obj.pk), form.changed_data)
        obj.full_clean()
        super().save_model(request, obj, form, change)
        SchoolSettings.objects.get_or_create(school=obj)
        record_audit_log(
            school=obj,
            user=request.user,
            action=AuditLog.Action.UPDATE if change else AuditLog.Action.CREATE,
            instance=obj,
            previous_values=previous,
            new_values=snapshot(
                obj,
                form.changed_data
                or [field.name for field in obj._meta.concrete_fields],
            ),
            request=request,
        )


@admin.register(SchoolSettings)
class SchoolSettingsAdmin(TenantScopedAdmin):
    list_display = ("school", "currency", "timezone", "payment_grace_period")
    list_filter = ("currency", "timezone")
    search_fields = ("school__name", "school__school_code")
