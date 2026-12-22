from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.academics.models import AcademicSession, Class
from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsSchoolAdministrator, IsSchoolMember
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.parents.models import Parent
from apps.parents.services import link_parent_to_student
from apps.students.models import Student, StudentEnrollment
from apps.students.serializers import (
    EnrollmentInputSerializer,
    LifecycleInputSerializer,
    StudentCreateSerializer,
    StudentEnrollmentSerializer,
    StudentProfileSerializer,
    StudentSerializer,
    TransferInputSerializer,
)
from apps.students.services import (
    change_student_status,
    enroll_student,
    register_student,
    transfer_student,
    update_student,
)


class StudentViewSet(ModelViewSet):
    queryset = Student.objects.select_related("school").prefetch_related(
        "enrollments",
        "parent_relationships",
    )
    serializer_class = StudentSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsSchoolAdministrator]
            if self.action
            in {
                "create",
                "update",
                "partial_update",
                "enroll",
                "transfer",
                "withdraw",
                "graduate",
            }
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return StudentProfileSerializer
        if self.action == "create":
            return StudentCreateSerializer
        return StudentSerializer

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        queryset = (
            self.queryset.filter(school=school)
            if school is not None
            else self.queryset.all()
        )
        roles = set(
            self.request.user.school_memberships.filter(
                school=school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        queryset = self.scope_queryset(queryset, roles)
        for field in ("status", "admission_number"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.query_params.get("class_id"):
            queryset = queryset.filter(
                enrollments__class_level_id=self.request.query_params["class_id"],
                enrollments__status=StudentEnrollment.Status.ENROLLED,
            )
        return queryset.distinct()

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

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        session_id = data.pop("academic_session_id", None)
        class_id = data.pop("class_id", None)
        enrollment_date = data.pop("enrollment_date", None)
        parent_links = data.pop("parent_links", [])
        if bool(session_id) != bool(class_id):
            raise ValidationError(
                "Provide both academic_session_id and class_id to enroll the student."
            )
        school = get_active_school(request)
        try:
            with transaction.atomic():
                student = register_student(
                    school=school,
                    actor=request.user,
                    **data,
                )
                if session_id:
                    session = AcademicSession.objects.filter(
                        pk=session_id,
                        school=school,
                    ).first()
                    class_level = Class.objects.filter(
                        pk=class_id,
                        school=school,
                    ).first()
                    if session is None or class_level is None:
                        raise Http404(
                            "Academic session or class not found in this school."
                        )
                    enroll_student(
                        student=student,
                        academic_session=session,
                        class_level=class_level,
                        enrollment_date=enrollment_date or timezone.localdate(),
                        actor=request.user,
                    )
                for parent_link in parent_links:
                    parent = Parent.objects.filter(
                        pk=parent_link["parent_id"],
                        school=school,
                    ).first()
                    if parent is None:
                        raise Http404("Parent not found in the active school.")
                    link_parent_to_student(
                        parent=parent,
                        student=student,
                        actor=request.user,
                        **{
                            key: value
                            for key, value in parent_link.items()
                            if key != "parent_id"
                        },
                    )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            StudentSerializer(student).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        student = self.get_object()
        serializer = self.get_serializer(
            student,
            data=request.data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        try:
            student = update_student(
                school=student.school,
                student_id=student.pk,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(StudentSerializer(student).data)

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Student records cannot be deleted.")

    @action(detail=True, methods=["post"])
    def enroll(self, request, pk=None):
        student = self.get_object()
        serializer = EnrollmentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        session = AcademicSession.objects.filter(
            pk=data["academic_session_id"],
            school=student.school,
        ).first()
        class_level = Class.objects.filter(
            pk=data["class_id"],
            school=student.school,
        ).first()
        if session is None or class_level is None:
            raise Http404("Academic session or class not found in this school.")
        try:
            enrollment = enroll_student(
                student=student,
                academic_session=session,
                class_level=class_level,
                enrollment_date=data["enrollment_date"],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            StudentEnrollmentSerializer(enrollment).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def transfer(self, request, pk=None):
        student = self.get_object()
        serializer = TransferInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        class_level = Class.objects.filter(
            pk=serializer.validated_data["class_id"],
            school=student.school,
        ).first()
        if class_level is None:
            raise Http404("Class not found in this school.")
        try:
            enrollment = transfer_student(
                student=student,
                class_level=class_level,
                effective_date=serializer.validated_data.get("effective_date"),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(StudentEnrollmentSerializer(enrollment).data)

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        return self._lifecycle(request, pk, Student.Status.WITHDRAWN)

    @action(detail=True, methods=["post"])
    def graduate(self, request, pk=None):
        return self._lifecycle(request, pk, Student.Status.GRADUATED)

    def _lifecycle(self, request, pk, new_status):
        student = self.get_object()
        serializer = LifecycleInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = change_student_status(
                student=student,
                status=new_status,
                actor=request.user,
                effective_date=serializer.validated_data.get("effective_date"),
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(StudentSerializer(updated).data)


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
