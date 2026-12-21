from django.db.models import Q

from apps.accounts.models import SchoolMembership
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.students.models import Student, StudentEnrollment
from apps.students.serializers import StudentEnrollmentSerializer, StudentSerializer


class StudentViewSet(TenantScopedReadOnlyViewSet):
    queryset = Student.objects.select_related("school")
    serializer_class = StudentSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        allowed = Q()
        if SchoolMembership.Role.PARENT in roles:
            allowed |= Q(
                parent_relationships__parent__user=self.request.user,
            )
        if SchoolMembership.Role.TEACHER in roles:
            allowed |= Q(
                enrollments__class_level__teacher_assignments__teacher=self.request.user,
            )
        return queryset.filter(allowed).distinct() if allowed else queryset.none()


class StudentEnrollmentViewSet(TenantScopedReadOnlyViewSet):
    queryset = StudentEnrollment.objects.select_related(
        "school",
        "student",
        "academic_session",
        "class_level",
    )
    serializer_class = StudentEnrollmentSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        allowed = Q()
        if SchoolMembership.Role.PARENT in roles:
            allowed |= Q(
                student__parent_relationships__parent__user=self.request.user,
            )
        if SchoolMembership.Role.TEACHER in roles:
            allowed |= Q(
                class_level__teacher_assignments__teacher=self.request.user,
            )
        return queryset.filter(allowed).distinct() if allowed else queryset.none()
