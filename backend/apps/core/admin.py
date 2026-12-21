from django.contrib import admin
from django.contrib.auth import get_user_model

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log, snapshot
from apps.schools.models import School


class TenantScopedAdmin(admin.ModelAdmin):
    readonly_fields = ("id", "created_at", "updated_at")
    write_roles = (
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
    )

    def get_queryset(self, request):
        return super().get_queryset(request).for_user(request.user)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        related_model = db_field.remote_field.model
        manager = related_model._default_manager
        if hasattr(manager, "for_user"):
            kwargs["queryset"] = manager.for_user(request.user)
        elif related_model is get_user_model() and not request.user.is_superuser:
            allowed_schools = School.objects.for_user(request.user)
            kwargs["queryset"] = manager.filter(
                school_memberships__school__in=allowed_schools,
                school_memberships__is_active=True,
            ).distinct()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj and "school" in {field.name for field in obj._meta.concrete_fields}:
            fields.append("school")
        return fields

    def _has_write_role(self, request, school=None):
        if request.user.is_superuser:
            return True
        memberships = SchoolMembership.objects.filter(
            user=request.user,
            is_active=True,
            role__in=self.write_roles,
        )
        if school is not None:
            memberships = memberships.filter(school=school)
        return memberships.exists()

    def has_add_permission(self, request):
        return super().has_add_permission(request) and self._has_write_role(request)

    def has_change_permission(self, request, obj=None):
        if not super().has_change_permission(request, obj):
            return False
        if obj is None:
            return self._has_write_role(request)
        return self._has_write_role(request, obj.school)

    def has_view_permission(self, request, obj=None):
        if not super().has_view_permission(request, obj):
            return False
        if obj is None:
            return True
        return self.get_queryset(request).filter(pk=obj.pk).exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not self._has_write_role(request, obj.school):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied("You do not have a write role in this school.")
        previous = {}
        if change:
            old_obj = type(obj)._default_manager.get(pk=obj.pk)
            previous = snapshot(old_obj, form.changed_data)
        obj.full_clean()
        super().save_model(request, obj, form, change)
        record_audit_log(
            school=obj.school,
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
