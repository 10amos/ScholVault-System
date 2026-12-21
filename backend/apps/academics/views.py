from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import (
    AcademicSession,
    Class,
    ClassTeacherAssignment,
    Term,
)
from apps.academics.serializers import (
    AcademicSessionSerializer,
    ClassSerializer,
    ClassTeacherAssignmentCreateSerializer,
    ClassTeacherAssignmentSerializer,
    TermSerializer,
)
from apps.academics.services import assign_class_teacher
from apps.accounts.models import SchoolMembership, User
from apps.accounts.tenancy import get_active_school
from apps.core.permissions import IsSchoolAdministrator
from apps.core.views import TenantScopedReadOnlyViewSet


class AcademicSessionViewSet(TenantScopedReadOnlyViewSet):
    queryset = AcademicSession.objects.select_related("school")
    serializer_class = AcademicSessionSerializer


class TermViewSet(TenantScopedReadOnlyViewSet):
    queryset = Term.objects.select_related("school", "academic_session")
    serializer_class = TermSerializer


class ClassViewSet(TenantScopedReadOnlyViewSet):
    queryset = Class.objects.select_related("school")
    serializer_class = ClassSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        if SchoolMembership.Role.TEACHER in roles:
            return queryset.filter(teacher_assignments__teacher=self.request.user)
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(
                enrollments__student__parent_relationships__parent__user=self.request.user
            ).distinct()
        return queryset.none()


class ClassTeacherAssignmentViewSet(TenantScopedReadOnlyViewSet):
    queryset = ClassTeacherAssignment.objects.select_related(
        "school",
        "class_level",
        "teacher",
    )
    serializer_class = ClassTeacherAssignmentSerializer

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        if SchoolMembership.Role.TEACHER in roles:
            return queryset.filter(teacher=self.request.user)
        return queryset.none()


class ClassTeacherAssignmentCreateView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]

    def post(self, request):
        serializer = ClassTeacherAssignmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request)
        class_level = Class.objects.filter(
            pk=serializer.validated_data["class_id"],
            school=school,
        ).first()
        teacher = User.objects.filter(
            pk=serializer.validated_data["teacher_id"],
            school_memberships__school=school,
            school_memberships__role=SchoolMembership.Role.TEACHER,
            school_memberships__is_active=True,
        ).first()
        if class_level is None or teacher is None:
            raise Http404("Class or active teacher membership not found.")
        try:
            assignment = assign_class_teacher(
                school=school,
                class_level=class_level,
                teacher=teacher,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            detail = (
                exc.message_dict
                if hasattr(exc, "message_dict")
                else {"detail": exc.messages}
            )
            raise ValidationError(detail) from exc
        return Response(
            {
                "id": str(assignment.pk),
                "class_id": str(class_level.pk),
                "teacher_id": str(teacher.pk),
            },
            status=status.HTTP_201_CREATED,
        )
