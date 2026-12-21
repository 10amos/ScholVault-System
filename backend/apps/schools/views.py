from apps.accounts.tenancy import get_active_school
from apps.core.permissions import IsSchoolAdministrator
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.schools.models import School, SchoolSettings
from apps.schools.serializers import SchoolSerializer, SchoolSettingsSerializer


class SchoolViewSet(TenantScopedReadOnlyViewSet):
    queryset = School.objects.all()
    serializer_class = SchoolSerializer

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        if school is not None:
            return School.objects.filter(pk=school.pk)
        return School.objects.for_user(self.request.user)


class SchoolSettingsViewSet(TenantScopedReadOnlyViewSet):
    queryset = SchoolSettings.objects.select_related("school")
    serializer_class = SchoolSettingsSerializer
    permission_classes = [IsSchoolAdministrator]
