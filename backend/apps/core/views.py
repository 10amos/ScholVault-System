from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ReadOnlyModelViewSet

from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import active_school_roles, get_active_school
from apps.core.permissions import IsSchoolMember


class TenantScopedReadOnlyViewSet(ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, IsSchoolMember]

    def scope_queryset(self, queryset, roles):
        return queryset

    def get_queryset(self):
        queryset = super().get_queryset()
        school = get_active_school(
            self.request, required=not self.request.user.is_superuser
        )
        if school is None:
            return queryset.for_user(self.request.user)
        if (
            not self.request.user.is_superuser
            and not SchoolMembership.objects.filter(
                user=self.request.user,
                school=school,
                is_active=True,
            ).exists()
        ):
            return queryset.none()
        self.request.active_school = school
        roles = active_school_roles(self.request, school)
        return self.scope_queryset(queryset.for_school(school), roles)
