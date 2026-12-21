from django.contrib import admin

from apps.accounts.models import SchoolMembership
from apps.core.admin import TenantScopedAdmin
from apps.parents.models import Parent, ParentStudentRelationship
from apps.schools.models import School


@admin.register(Parent)
class ParentAdmin(TenantScopedAdmin):
    list_display = ("user", "school", "occupation")
    list_filter = ("school",)
    search_fields = ("user__email", "user__first_name", "user__last_name")
    autocomplete_fields = ("school", "user")

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        formfield = super().formfield_for_foreignkey(db_field, request, **kwargs)
        if db_field.name == "user":
            allowed_schools = School.objects.for_user(request.user)
            formfield.queryset = formfield.queryset.filter(
                school_memberships__school__in=allowed_schools,
                school_memberships__role=SchoolMembership.Role.PARENT,
                school_memberships__is_active=True,
            ).distinct()
        return formfield


@admin.register(ParentStudentRelationship)
class ParentStudentRelationshipAdmin(TenantScopedAdmin):
    list_display = (
        "parent",
        "student",
        "relationship_type",
        "is_primary_contact",
        "can_receive_notifications",
    )
    list_filter = (
        "school",
        "relationship_type",
        "is_primary_contact",
        "can_receive_notifications",
    )
    search_fields = ("parent__user__email", "student__admission_number")
    autocomplete_fields = ("school", "parent", "student")
