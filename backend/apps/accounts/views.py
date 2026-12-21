from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import update_last_login
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    PermissionDenied,
    ValidationError,
)
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.auth_services import (
    accept_staff_invitation,
    check_password_reuse,
    invalidate_refresh_tokens,
    issue_email_verification,
    issue_parent_invitation,
    issue_staff_invitation,
    record_auth_event,
    register_parent_from_invitation,
    send_password_reset,
    store_current_password,
    verify_email,
)
from apps.accounts.cookies import (
    clear_auth_cookies,
    set_active_school_cookie,
    set_auth_cookies,
)
from apps.accounts.models import (
    AuthEvent,
    ParentRegistrationInvitation,
    SchoolMembership,
    StaffInvitation,
)
from apps.accounts.serializers import (
    ActiveSchoolSerializer,
    EmailSerializer,
    LoginSerializer,
    MembershipAdminSerializer,
    MembershipSummarySerializer,
    ParentInvitationCreateSerializer,
    ParentRegistrationSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    SchoolMembershipSerializer,
    StaffInvitationAcceptSerializer,
    StaffInvitationCreateSerializer,
    TokenSerializer,
    UserProfileSerializer,
)
from apps.accounts.services import revoke_school_membership
from apps.accounts.tenancy import get_active_school
from apps.core.permissions import IsPlatformSuperAdmin, IsSchoolAdministrator
from apps.schools.models import School
from apps.students.models import Student

User = get_user_model()


def _session_data(user):
    memberships = list(
        SchoolMembership.objects.filter(user=user, is_active=True)
        .select_related("school")
        .order_by("school__name", "role")
    )
    serialized_memberships = MembershipSummarySerializer(
        memberships,
        many=True,
    ).data
    school_ids = {membership.school_id for membership in memberships}
    active_school_id = next(iter(school_ids)) if len(school_ids) == 1 else None
    if active_school_id and memberships[0].school.status != School.Status.ACTIVE:
        active_school_id = None
    return {
        "user": {
            "id": str(user.pk),
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "phone_number": user.phone_number,
            "email_verified": user.email_verified,
            "is_active": user.is_active,
            "is_superuser": user.is_superuser,
        },
        "memberships": serialized_memberships,
        "active_school": ({"id": str(active_school_id)} if active_school_id else None),
    }, active_school_id


def _issue_session(user, response):
    refresh = RefreshToken.for_user(user)
    access = refresh.access_token
    update_last_login(None, user)
    clear_auth_cookies(response)
    set_auth_cookies(response, access_token=access, refresh_token=refresh)
    payload, school_id = _session_data(user)
    response.data = payload
    if school_id:
        set_active_school_cookie(response, school_id)
    return response


class AuthScopedThrottle(ScopedRateThrottle):
    pass


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CSRFTokenView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        from django.middleware.csrf import get_token

        return Response({"csrfToken": get_token(request._request)})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = authenticate(
            request=request,
            email=email,
            password=serializer.validated_data["password"],
        )
        if user is None:
            record_auth_event(
                action=AuthEvent.Action.LOGIN_FAILURE,
                request=request,
            )
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.email_verified:
            record_auth_event(
                action=AuthEvent.Action.LOGIN_FAILURE,
                request=request,
                user=user,
            )
            return Response(
                {"detail": "Verify your email address before signing in."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        record_auth_event(
            action=AuthEvent.Action.LOGIN_SUCCESS,
            request=request,
            user=user,
        )
        response = Response(status=status.HTTP_200_OK)
        return _issue_session(user, response)


@method_decorator(csrf_protect, name="dispatch")
class RefreshView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if not raw_refresh:
            return Response(
                {"detail": "Authentication credentials are missing or invalid."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            refresh = RefreshToken(raw_refresh)
            user = User.objects.filter(pk=refresh["user_id"]).first()
            if user is None or not user.is_active or not user.email_verified:
                refresh.blacklist()
                return Response(
                    {"detail": "Authentication credentials are missing or invalid."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            serializer = TokenRefreshSerializer(data={"refresh": raw_refresh})
            serializer.is_valid(raise_exception=True)
        except TokenError:
            return Response(
                {"detail": "Authentication credentials are missing or invalid."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except AuthenticationFailed:
            return Response(
                {"detail": "Authentication credentials are missing or invalid."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        response = Response({"status": "authenticated"})
        return set_auth_cookies(
            response,
            access_token=serializer.validated_data["access"],
            refresh_token=serializer.validated_data.get("refresh", raw_refresh),
        )


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        if raw_refresh:
            try:
                refresh = RefreshToken(raw_refresh)
                user = User.objects.filter(pk=refresh["user_id"]).first()
                refresh.blacklist()
                record_auth_event(
                    action=AuthEvent.Action.LOGOUT,
                    request=request,
                    user=user,
                )
            except TokenError:
                pass
        response = Response(status=status.HTTP_204_NO_CONTENT)
        return clear_auth_cookies(response)


class ParentRegistrationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_register"

    def post(self, request):
        serializer = ParentRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = register_parent_from_invitation(
            email=data["email"],
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone_number=data["phone_number"],
            reference=data["reference"],
            request=request,
        )
        if user is None:
            raise ValidationError(
                {
                    "reference": (
                        "This school registration reference is invalid or expired."
                    )
                }
            )
        return Response(
            {
                "message": (
                    "Registration received. Check your email to verify your account."
                )
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_email"

    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = verify_email(serializer.validated_data["token"])
        record_auth_event(
            action=AuthEvent.Action.EMAIL_VERIFIED,
            request=request,
            user=user,
        )
        return Response({"message": "Email verified successfully."})


class ResendVerificationView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_email"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"],
            is_active=True,
            email_verified=False,
        ).first()
        if user:
            issue_email_verification(user)
        return Response(
            {"message": "If the account can be verified, an email has been sent."}
        )


class PasswordResetRequestView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"],
            is_active=True,
        ).first()
        if user:
            record_auth_event(
                action=AuthEvent.Action.PASSWORD_RESET_REQUEST,
                request=request,
                user=user,
            )
            send_password_reset(user)
        return Response(
            {
                "message": (
                    "If an account exists for this email, reset instructions "
                    "have been sent."
                )
            }
        )


class PasswordResetConfirmView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            uid = force_str(urlsafe_base64_decode(data["uid"]))
            user = User.objects.get(pk=uid)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist) as exc:
            raise AuthenticationFailed(
                "The password reset link is invalid or expired."
            ) from exc
        if not default_token_generator.check_token(user, data["token"]):
            raise AuthenticationFailed("The password reset link is invalid or expired.")

        try:
            password_validation.validate_password(data["new_password"], user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": list(exc.messages)}) from exc
        check_password_reuse(user, data["new_password"])
        with transaction.atomic():
            store_current_password(user)
            user.set_password(data["new_password"])
            user.save(update_fields=["password", "updated_at"])
            invalidate_refresh_tokens(user)
            record_auth_event(
                action=AuthEvent.Action.PASSWORD_RESET,
                request=request,
                user=user,
            )
        return Response({"message": "Password reset successfully."})


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        if not check_password(data["current_password"], user.password):
            return Response(
                {"current_password": ["Current password is incorrect."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        check_password_reuse(user, data["new_password"])
        with transaction.atomic():
            store_current_password(user)
            user.set_password(data["new_password"])
            user.save(update_fields=["password", "updated_at"])
            invalidate_refresh_tokens(user)
            record_auth_event(
                action=AuthEvent.Action.PASSWORD_CHANGED,
                request=request,
                user=user,
            )
        response = Response({"message": "Password changed successfully."})
        return clear_auth_cookies(response)


class MembershipsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        memberships = (
            SchoolMembership.objects.filter(user=request.user, is_active=True)
            .select_related("school")
            .order_by("school__name", "role")
        )
        return Response(MembershipSummarySerializer(memberships, many=True).data)


class MembershipRevokeView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]

    def post(self, request, membership_id):
        school = get_active_school(request)
        membership = SchoolMembership.objects.filter(
            pk=membership_id,
            school=school,
        ).first()
        if membership is None:
            raise Http404("Membership not found.")
        membership = revoke_school_membership(
            membership=membership,
            actor=request.user,
            request=request,
        )
        return Response(
            {
                "id": str(membership.pk),
                "is_active": membership.is_active,
            }
        )


class SchoolMembershipListView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]

    def get(self, request):
        school = get_active_school(request)
        memberships = (
            SchoolMembership.objects.filter(school=school)
            .select_related("user", "school")
            .order_by("user__last_name", "user__first_name", "role")
        )
        return Response(MembershipAdminSerializer(memberships, many=True).data)


class ActiveSchoolView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ActiveSchoolSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school_id = serializer.validated_data["school_id"]
        if request.user.is_superuser:
            school = School.objects.filter(pk=school_id).first()
        else:
            membership = (
                SchoolMembership.objects.select_related("school")
                .filter(
                    user=request.user,
                    school_id=school_id,
                    is_active=True,
                )
                .first()
            )
            school = membership.school if membership else None
        if school is None:
            raise PermissionDenied("This school is not an active membership.")
        if not request.user.is_superuser and school.status != School.Status.ACTIVE:
            raise PermissionDenied("This school is not currently active.")
        request.active_school = school
        response = Response(
            {
                "active_school": {"id": str(school.pk), "name": school.name},
                "roles": list(
                    SchoolMembership.objects.filter(
                        user=request.user,
                        school=school,
                        is_active=True,
                    ).values_list("role", flat=True)
                ),
            }
        )
        return set_active_school_cookie(response, school.pk)


class MeView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        try:
            request.active_school = get_active_school(request, required=False)
        except PermissionDenied:
            request.active_school = None
        return Response(
            UserProfileSerializer(request.user, context={"request": request}).data
        )

    def patch(self, request):
        try:
            request.active_school = get_active_school(request, required=False)
        except PermissionDenied:
            request.active_school = None
        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class StaffInvitationCreateView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_invitation"

    def post(self, request):
        serializer = StaffInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request)
        invitation = issue_staff_invitation(
            school=school,
            email=serializer.validated_data["email"],
            role=serializer.validated_data["role"],
            invited_by=request.user,
            request=request,
        )
        return Response(
            {
                "id": str(invitation.pk),
                "email": invitation.email,
                "role": invitation.intended_role,
                "expires_at": invitation.expires_at,
                "status": invitation.status,
            },
            status=status.HTTP_201_CREATED,
        )


class ParentInvitationCreateView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_invitation"

    def post(self, request):
        serializer = ParentInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request)
        student = Student.objects.filter(
            pk=serializer.validated_data["student_id"],
            school=school,
        ).first()
        if student is None:
            raise Http404("Student not found in the active school.")
        invitation = issue_parent_invitation(
            school=school,
            email=serializer.validated_data["email"],
            student=student,
            relationship_type=serializer.validated_data["relationship_type"],
            invited_by=request.user,
            request=request,
        )
        return Response(
            {
                "id": str(invitation.pk),
                "email": invitation.email,
                "student_id": str(invitation.student_id),
                "expires_at": invitation.expires_at,
                "status": invitation.status,
            },
            status=status.HTTP_201_CREATED,
        )


class StaffInvitationAcceptView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthScopedThrottle]
    throttle_scope = "auth_invitation"

    def post(self, request):
        serializer = StaffInvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        authenticated_user = (
            request.user if request.user and request.user.is_authenticated else None
        )
        user_fields = data if "password" in data else None
        user = accept_staff_invitation(
            raw_token=data["token"],
            user=authenticated_user,
            request=request,
            user_fields=user_fields,
        )
        if user is None:
            raise ValidationError({"token": "This invitation is invalid or expired."})
        return _issue_session(user, Response(status=status.HTTP_200_OK))


class InvitationCancelView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]

    def post(self, request, invitation_type, invitation_id):
        if invitation_type not in {"staff", "parent"}:
            raise Http404("Invitation not found.")
        school = get_active_school(request)
        model = (
            StaffInvitation
            if invitation_type == "staff"
            else ParentRegistrationInvitation
        )
        invitation = model.objects.filter(
            pk=invitation_id,
            school=school,
        ).first()
        if invitation is None:
            raise Http404("Invitation not found.")
        if invitation.status != invitation.Status.PENDING:
            raise PermissionDenied("Only pending invitations can be canceled.")
        if invitation.expires_at <= timezone.now():
            invitation.status = invitation.Status.EXPIRED
            invitation.save(update_fields=["status", "updated_at"])
            raise PermissionDenied("Only unexpired invitations can be canceled.")
        invitation.status = invitation.Status.CANCELED
        invitation.canceled_at = timezone.now()
        invitation.save(update_fields=["status", "canceled_at", "updated_at"])
        record_auth_event(
            action=AuthEvent.Action.INVITATION_CANCELED,
            request=request,
            user=request.user,
            school=school,
        )
        return Response({"message": "Invitation canceled."})


class AccountStatusView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformSuperAdmin]

    def post(self, request, user_id, action):
        if action not in {"suspend", "reactivate"}:
            raise Http404("Action not found.")
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            raise Http404("User not found.")
        if user.pk == request.user.pk:
            raise PermissionDenied("You cannot suspend or reactivate your own account.")
        if user.is_superuser and action == "suspend":
            raise PermissionDenied(
                "Platform superuser accounts cannot be suspended here."
            )

        should_be_active = action == "reactivate"
        if user.is_active == should_be_active:
            return Response({"status": "unchanged"})
        with transaction.atomic():
            user.is_active = should_be_active
            user.save(update_fields=["is_active", "updated_at"])
            if not should_be_active:
                invalidate_refresh_tokens(user)
            record_auth_event(
                action=(
                    AuthEvent.Action.ACCOUNT_REACTIVATED
                    if should_be_active
                    else AuthEvent.Action.ACCOUNT_SUSPENDED
                ),
                request=request,
                user=user,
            )
        return Response({"status": "active" if should_be_active else "suspended"})


class SchoolStatusView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformSuperAdmin]

    def post(self, request, school_id, action):
        if action not in {"suspend", "reactivate"}:
            raise Http404("Action not found.")
        school = School.objects.filter(pk=school_id).first()
        if school is None:
            raise Http404("School not found.")
        new_status = (
            School.Status.ACTIVE if action == "reactivate" else School.Status.SUSPENDED
        )
        if school.status == new_status:
            return Response({"status": school.status})
        school.status = new_status
        school.save(update_fields=["status", "updated_at"])
        record_auth_event(
            action=(
                AuthEvent.Action.SCHOOL_REACTIVATED
                if action == "reactivate"
                else AuthEvent.Action.SCHOOL_SUSPENDED
            ),
            request=request,
            user=request.user,
            school=school,
        )
        return Response({"status": school.status})


class SchoolMembershipViewSet(ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SchoolMembershipSerializer

    def get_queryset(self):
        return SchoolMembership.objects.filter(
            user=self.request.user,
            is_active=True,
        ).select_related("school")
