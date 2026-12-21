from django.db.models import Q

from apps.accounts.models import SchoolMembership
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.parents.models import Parent, ParentStudentRelationship
from apps.parents.serializers import (
    ParentSerializer,
    ParentStudentRelationshipSerializer,
)


class ParentViewSet(TenantScopedReadOnlyViewSet):
    queryset = Parent.objects.select_related("school", "user")
    serializer_class = ParentSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(user=self.request.user)
        return queryset.none()


class ParentStudentRelationshipViewSet(TenantScopedReadOnlyViewSet):
    queryset = ParentStudentRelationship.objects.select_related(
        "school",
        "parent",
        "student",
    )
    serializer_class = ParentStudentRelationshipSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        allowed = Q()
        if SchoolMembership.Role.PARENT in roles:
            allowed |= Q(parent__user=self.request.user)
        if SchoolMembership.Role.TEACHER in roles:
            allowed |= Q(
                student__enrollments__class_level__teacher_assignments__teacher=self.request.user,
            )
        return queryset.filter(allowed).distinct() if allowed else queryset.none()
