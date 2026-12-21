from django.core.exceptions import ObjectDoesNotExist
from rest_framework.permissions import BasePermission

from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import active_school_roles, get_active_school


class IsSchoolMember(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True
        school = get_active_school(request, required=False)
        return bool(
            school
            and SchoolMembership.objects.filter(
                user=request.user,
                school=school,
                is_active=True,
            ).exists()
        )

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        try:
            school = obj.school
        except (AttributeError, ObjectDoesNotExist):
            return False
        return SchoolMembership.objects.filter(
            user=request.user,
            school=school,
            is_active=True,
        ).exists()


class HasSchoolRole(IsSchoolMember):
    allowed_roles = ()

    def has_permission(self, request, view):
        if request.user and request.user.is_superuser:
            return True
        if not super().has_permission(request, view):
            return False
        return bool(active_school_roles(request) & set(self.allowed_roles))

    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
        try:
            school = obj.school
        except (AttributeError, ObjectDoesNotExist):
            return False
        return SchoolMembership.objects.filter(
            user=request.user,
            school=school,
            is_active=True,
            role__in=self.allowed_roles,
        ).exists()


class HasActiveSchoolMembership(IsSchoolMember):
    def has_permission(self, request, view):
        if request.user and request.user.is_superuser:
            return True
        return super().has_permission(request, view)


class IsSchoolAdministrator(HasSchoolRole):
    allowed_roles = (
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
    )


class IsSuperAdmin(HasSchoolRole):
    allowed_roles = (SchoolMembership.Role.SUPER_ADMIN,)

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_superuser or super().has_permission(request, view))
        )


class IsSchoolAdmin(HasSchoolRole):
    allowed_roles = (SchoolMembership.Role.SCHOOL_ADMIN,)


class IsSchoolAccountant(HasSchoolRole):
    allowed_roles = (SchoolMembership.Role.SCHOOL_ACCOUNTANT,)


class IsTeacher(HasSchoolRole):
    allowed_roles = (SchoolMembership.Role.TEACHER,)


class IsParent(HasSchoolRole):
    allowed_roles = (SchoolMembership.Role.PARENT,)


class IsFinancialStaff(HasSchoolRole):
    allowed_roles = (
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
        SchoolMembership.Role.SCHOOL_ACCOUNTANT,
    )


class IsPlatformSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated and request.user.is_superuser
        )
