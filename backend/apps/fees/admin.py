from django.contrib import admin

from apps.accounts.models import SchoolMembership
from apps.core.admin import TenantScopedAdmin
from apps.fees.models import FeeCategory, FeeStructure


@admin.register(FeeCategory)
class FeeCategoryAdmin(TenantScopedAdmin):
    write_roles = (
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.SCHOOL_ACCOUNTANT,
    )
    list_display = ("name", "school", "is_active", "created_at")
    list_filter = ("school", "is_active")
    search_fields = ("name", "school__name")
    autocomplete_fields = ("school",)


@admin.register(FeeStructure)
class FeeStructureAdmin(TenantScopedAdmin):
    write_roles = (
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.SCHOOL_ACCOUNTANT,
    )
    list_display = (
        "fee_category",
        "school",
        "academic_session",
        "term",
        "class_level",
        "amount",
        "effective_from",
        "effective_until",
    )
    list_filter = ("school", "academic_session", "term", "class_level")
    search_fields = ("fee_category__name", "class_level__name")
    autocomplete_fields = (
        "school",
        "academic_session",
        "term",
        "class_level",
        "fee_category",
    )

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj:
            fields.extend(
                [
                    "academic_session",
                    "term",
                    "class_level",
                    "fee_category",
                    "amount",
                    "effective_from",
                    "effective_until",
                    "is_mandatory",
                ]
            )
        return fields
