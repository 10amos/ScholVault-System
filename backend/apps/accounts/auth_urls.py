from django.urls import path

from apps.accounts.views import (
    AccountStatusView,
    ActiveSchoolView,
    CSRFTokenView,
    InvitationCancelView,
    LoginView,
    LogoutView,
    MembershipRevokeView,
    MembershipsView,
    MeView,
    ParentInvitationCreateView,
    ParentRegistrationView,
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RefreshView,
    ResendVerificationView,
    SchoolMembershipListView,
    SchoolStatusView,
    StaffInvitationAcceptView,
    StaffInvitationCreateView,
    VerifyEmailView,
)

app_name = "auth"

urlpatterns = [
    path("csrf/", CSRFTokenView.as_view(), name="csrf"),
    path("register/parent/", ParentRegistrationView.as_view(), name="register-parent"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("refresh/", RefreshView.as_view(), name="refresh"),
    path("verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path(
        "resend-verification/",
        ResendVerificationView.as_view(),
        name="resend-verification",
    ),
    path("password/reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path(
        "password/reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path("password/change/", PasswordChangeView.as_view(), name="password-change"),
    path("me/", MeView.as_view(), name="me"),
    path("me/memberships/", MembershipsView.as_view(), name="me-memberships"),
    path("me/active-school/", ActiveSchoolView.as_view(), name="active-school"),
    path(
        "memberships/<uuid:membership_id>/revoke/",
        MembershipRevokeView.as_view(),
        name="membership-revoke",
    ),
    path(
        "school-memberships/",
        SchoolMembershipListView.as_view(),
        name="school-memberships",
    ),
    path(
        "invitations/staff/", StaffInvitationCreateView.as_view(), name="staff-invite"
    ),
    path(
        "invitations/parent/",
        ParentInvitationCreateView.as_view(),
        name="parent-invite",
    ),
    path(
        "invitations/accept/",
        StaffInvitationAcceptView.as_view(),
        name="invitation-accept",
    ),
    path(
        "invitations/<str:invitation_type>/<uuid:invitation_id>/cancel/",
        InvitationCancelView.as_view(),
        name="invitation-cancel",
    ),
    path(
        "users/<uuid:user_id>/<str:action>/",
        AccountStatusView.as_view(),
        name="account-status",
    ),
    path(
        "schools/<uuid:school_id>/<str:action>/",
        SchoolStatusView.as_view(),
        name="school-status",
    ),
]
