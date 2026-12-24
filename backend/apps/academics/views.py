from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.http import Http404
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.academics.models import (
    AcademicSession,
    Class,
    ClassTeacherAssignment,
    Term,
)
from apps.academics.serializers import (
    AcademicSessionSerializer,
    AcademicSessionWriteSerializer,
    ClassSerializer,
    ClassTeacherAssignmentCreateSerializer,
    ClassTeacherAssignmentSerializer,
    ClassWriteSerializer,
    TermSerializer,
    TermWriteSerializer,
)
from apps.academics.services import (
    archive_class,
    assign_class_teacher,
    create_academic_session,
    create_class,
    create_term,
    set_current_academic_session,
    update_academic_session,
    update_class,
    update_term,
)
from apps.accounts.models import SchoolMembership, User
from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsSchoolAdministrator, IsSchoolMember
from apps.core.views import TenantScopedReadOnlyViewSet


class AcademicSessionViewSet(ModelViewSet):
    queryset = AcademicSession.objects.select_related("school")
    serializer_class = AcademicSessionSerializer
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsSchoolAdministrator]
            if self.action
            in {"create", "update", "partial_update", "activate", "archive"}
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        return (
            AcademicSessionWriteSerializer
            if self.action in {"create", "update", "partial_update"}
            else AcademicSessionSerializer
        )

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        return (
            self.queryset.filter(school=school)
            if school is not None
            else self.queryset.all()
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request, required=False)
        if school is None:
            raise ValidationError(
                {
                    "school": (
                        "Select an active school before creating an academic session."
                    )
                }
            )
        try:
            session = create_academic_session(
                school=school,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            AcademicSessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        session = self.get_object()
        serializer = self.get_serializer(session, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            session = update_academic_session(
                school=session.school,
                session_id=session.pk,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(AcademicSessionSerializer(session).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        session = self.get_object()
        session = set_current_academic_session(
            school=session.school,
            session_id=session.pk,
            actor=request.user,
        )
        return Response(AcademicSessionSerializer(session).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        session = self.get_object()
        if session.status != AcademicSession.Status.COMPLETED:
            raise ValidationError("Only completed academic sessions can be archived.")
        session = update_academic_session(
            school=session.school,
            session_id=session.pk,
            actor=request.user,
            status=AcademicSession.Status.ARCHIVED,
        )
        return Response(AcademicSessionSerializer(session).data)

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Academic session records cannot be deleted.")


class TermViewSet(ModelViewSet):
    queryset = Term.objects.select_related("school", "academic_session")
    serializer_class = TermSerializer
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsSchoolAdministrator]
            if self.action
            in {
                "create",
                "update",
                "partial_update",
                "activate",
                "close",
            }
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        return (
            TermWriteSerializer
            if self.action in {"create", "update", "partial_update"}
            else TermSerializer
        )

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        return (
            self.queryset.filter(school=school)
            if school is not None
            else self.queryset.all()
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        session = data.pop("academic_session")
        try:
            term = create_term(
                school=get_active_school(request),
                academic_session=session,
                actor=request.user,
                **data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(TermSerializer(term).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        term = self.get_object()
        serializer = self.get_serializer(term, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            term = update_term(
                school=term.school,
                term_id=term.pk,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(TermSerializer(term).data)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        term = self.get_object()
        term = update_term(
            school=term.school,
            term_id=term.pk,
            actor=request.user,
            status=Term.Status.ACTIVE,
        )
        return Response(TermSerializer(term).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        term = self.get_object()
        term = update_term(
            school=term.school,
            term_id=term.pk,
            actor=request.user,
            status=Term.Status.COMPLETED,
        )
        return Response(TermSerializer(term).data)

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Academic term records cannot be deleted.")


class ClassViewSet(ModelViewSet):
    queryset = Class.objects.select_related("school").annotate(
        active_student_count=Count(
            "enrollments",
            filter=Q(enrollments__status="ENROLLED"),
            distinct=True,
        )
    )
    serializer_class = ClassSerializer
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsSchoolAdministrator]
            if self.action
            in {
                "create",
                "update",
                "partial_update",
                "archive",
            }
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        return (
            ClassWriteSerializer
            if self.action in {"create", "update", "partial_update"}
            else ClassSerializer
        )

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        queryset = self.queryset
        if school is not None:
            queryset = queryset.filter(school=school)
            roles = set(
                self.request.user.school_memberships.filter(
                    school=school,
                    is_active=True,
                ).values_list("role", flat=True)
            )
        else:
            roles = set()
        return self.scope_queryset(queryset, roles)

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

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            school_class = create_class(
                school=get_active_school(request),
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            ClassSerializer(school_class).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        school_class = self.get_object()
        serializer = self.get_serializer(
            school_class, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        try:
            school_class = update_class(
                school=school_class.school,
                class_id=school_class.pk,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(ClassSerializer(school_class).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        school_class = self.get_object()
        school_class = archive_class(
            school=school_class.school,
            class_id=school_class.pk,
            actor=request.user,
        )
        return Response(ClassSerializer(school_class).data)

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Class records cannot be deleted; archive them instead.")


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
