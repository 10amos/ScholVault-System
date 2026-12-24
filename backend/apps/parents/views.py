from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import Http404
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.viewsets import ModelViewSet

from apps.accounts.auth_services import (
    issue_email_verification,
    issue_parent_invitation,
    record_auth_event,
    resend_parent_invitation,
)
from apps.accounts.models import AuthEvent, SchoolMembership, User
from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsSchoolAdministrator, IsSchoolMember
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.parents.models import Parent, ParentStudentRelationship
from apps.parents.serializers import (
    ParentDetailSerializer,
    ParentInvitationRequestSerializer,
    ParentInvitationResendSerializer,
    ParentSerializer,
    ParentStudentLinkSerializer,
    ParentStudentRelationshipSerializer,
    ParentWriteSerializer,
)
from apps.parents.services import (
    link_parent_to_student,
    register_parent,
    unlink_parent_from_student,
    update_parent,
)
from apps.students.models import Student


class ParentViewSet(ModelViewSet):
    queryset = Parent.objects.select_related("school", "user")
    serializer_class = ParentSerializer
    pagination_class = OptionalLimitOffsetPagination
    throttle_scope = "auth_invitation"

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsSchoolAdministrator]
            if self.action
            in {
                "create",
                "update",
                "partial_update",
                "invite",
                "invitations",
                "resend_invitation",
                "link_student",
                "unlink_student",
            }
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ParentDetailSerializer
        if self.action in {"create", "update", "partial_update"}:
            return ParentWriteSerializer
        return ParentSerializer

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
            queryset = queryset.for_user(self.request.user)
            roles = set()
        queryset = self.scope_queryset(queryset, roles)
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(user__email__icontains=search)
            )
        if self.request.query_params.get("email_verified") in {"true", "false"}:
            queryset = queryset.filter(
                user__email_verified=(
                    self.request.query_params["email_verified"] == "true"
                )
            )
        return queryset

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(user=self.request.user)
        return queryset.none()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user_id = serializer.validated_data.get("user_id")
        if user_id is None:
            raise ValidationError(
                {"user_id": "Select an existing parent account created by invitation."}
            )
        school = get_active_school(request)
        user = User.objects.filter(
            pk=user_id,
            school_memberships__school=school,
            school_memberships__is_active=True,
            school_memberships__role=SchoolMembership.Role.PARENT,
        ).first()
        if user is None:
            raise Http404("Parent account not found in the active school.")
        fields = {
            key: value
            for key, value in serializer.validated_data.items()
            if key != "user_id"
        }
        try:
            parent = register_parent(
                user=user, school=school, actor=request.user, **fields
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            ParentDetailSerializer(parent).data, status=status.HTTP_201_CREATED
        )

    def update(self, request, *args, **kwargs):
        parent = self.get_object()
        serializer = self.get_serializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        changes = {
            key: value
            for key, value in serializer.validated_data.items()
            if key != "user_id"
        }
        if "user_id" in serializer.validated_data:
            raise ValidationError(
                {"user_id": "Parent account ownership cannot change."}
            )
        try:
            parent = update_parent(parent=parent, actor=request.user, **changes)
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(ParentDetailSerializer(parent).data)

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Parent records cannot be deleted.")

    @action(detail=True, methods=["post"], url_path="invite")
    def invite(self, request, pk=None):
        parent = self.get_object()
        if parent.user.email_verified:
            return Response(
                {"detail": "This parent account is already verified."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        issue_email_verification(parent.user)
        record_auth_event(
            action=AuthEvent.Action.INVITATION_CREATED,
            request=request,
            user=request.user,
            school=parent.school,
        )
        return Response(
            {"message": "A verification invitation has been sent."},
            status=status.HTTP_202_ACCEPTED,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="invitations",
        throttle_classes=[ScopedRateThrottle],
    )
    def invitations(self, request):
        serializer = ParentInvitationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request)
        student = Student.objects.filter(
            pk=serializer.validated_data["student_id"],
            school=school,
        ).first()
        if student is None:
            raise Http404("Student not found in the active school.")
        try:
            invitation = issue_parent_invitation(
                school=school,
                email=serializer.validated_data["email"],
                student=student,
                relationship_type=serializer.validated_data["relationship_type"],
                invited_by=request.user,
                request=request,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        record_auth_event(
            action=AuthEvent.Action.INVITATION_CREATED,
            request=request,
            user=request.user,
            school=school,
        )
        return Response(
            {
                "id": str(invitation.pk),
                "email": invitation.email,
                "student_id": str(invitation.student_id),
                "status": invitation.status,
                "expires_at": invitation.expires_at,
                "email_delivery": (
                    "local_outbox"
                    if settings.EMAIL_BACKEND
                    == "django.core.mail.backends.filebased.EmailBackend"
                    else "provider"
                ),
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="invitations/resend",
        throttle_classes=[ScopedRateThrottle],
    )
    def resend_invitation(self, request):
        serializer = ParentInvitationResendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            invitation = resend_parent_invitation(
                school=get_active_school(request),
                email=serializer.validated_data["email"],
                invited_by=request.user,
                request=request,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            {
                "id": str(invitation.pk),
                "email": invitation.email,
                "student_id": str(invitation.student_id),
                "status": invitation.status,
                "expires_at": invitation.expires_at,
                "email_delivery": (
                    "local_outbox"
                    if settings.EMAIL_BACKEND
                    == "django.core.mail.backends.filebased.EmailBackend"
                    else "provider"
                ),
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="link-student")
    def link_student(self, request, pk=None):
        parent = self.get_object()
        serializer = ParentStudentLinkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        student = Student.objects.filter(
            pk=serializer.validated_data["student_id"],
            school=parent.school,
        ).first()
        if student is None:
            raise Http404("Student not found in the active school.")
        try:
            relationship = link_parent_to_student(
                parent=parent,
                student=student,
                actor=request.user,
                **{
                    key: value
                    for key, value in serializer.validated_data.items()
                    if key != "student_id"
                },
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            ParentStudentRelationshipSerializer(relationship).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["delete"],
        url_path=r"students/(?P<student_id>[0-9a-f-]+)",
    )
    def unlink_student(self, request, pk=None, student_id=None):
        parent = self.get_object()
        student = Student.objects.filter(
            pk=student_id,
            school=parent.school,
        ).first()
        if student is None:
            raise Http404("Student not found in the active school.")
        try:
            unlink_parent_from_student(
                parent=parent,
                student=student,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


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
