import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from apps.accounts.models import (
    AuthEvent,
    EmailVerificationToken,
    ParentRegistrationInvitation,
    PasswordHistory,
    SchoolMembership,
    StaffInvitation,
)
from apps.accounts.services import assign_school_role
from apps.parents.models import ParentStudentRelationship
from apps.parents.services import link_parent_to_student, register_parent

User = get_user_model()
INVITATION_TTL = timedelta(days=7)
VERIFICATION_TTL = timedelta(hours=24)


def token_digest(raw_token):
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def request_metadata(request):
    return {
        "ip_address": request.META.get("REMOTE_ADDR") or None,
        "user_agent": request.META.get("HTTP_USER_AGENT", "")[:512],
    }


def record_auth_event(*, action, request, user=None, school=None):
    return AuthEvent.objects.create(
        action=action,
        user=user,
        school=school,
        **request_metadata(request),
    )


def _send_email(subject, body, recipient):
    send_mail(
        subject,
        body,
        settings.DEFAULT_FROM_EMAIL,
        [recipient],
        fail_silently=False,
    )


@transaction.atomic
def issue_email_verification(user):
    now = timezone.now()
    EmailVerificationToken.objects.filter(
        user=user,
        used_at__isnull=True,
    ).update(used_at=now)
    raw_token = secrets.token_urlsafe(32)
    EmailVerificationToken.objects.create(
        user=user,
        token_digest=token_digest(raw_token),
        expires_at=now + VERIFICATION_TTL,
    )
    link = f"{settings.FRONTEND_URL}/verify-email?token={raw_token}"
    transaction.on_commit(
        lambda: _send_email(
            "Verify your ScholVault email",
            f"Verify your email address using this link:\n\n{link}\n\n"
            "This link expires in 24 hours.",
            user.email,
        )
    )


@transaction.atomic
def verify_email(raw_token):
    try:
        verification = (
            EmailVerificationToken.objects.select_for_update()
            .select_related("user")
            .get(token_digest=token_digest(raw_token))
        )
    except EmailVerificationToken.DoesNotExist as exc:
        raise ValidationError(
            {"token": "This verification link is invalid or expired."}
        ) from exc
    if verification.used_at or verification.expires_at <= timezone.now():
        raise ValidationError(
            {"token": "This verification link is invalid or expired."}
        )

    user = verification.user
    user.email_verified = True
    user.email_verified_at = timezone.now()
    user.save(update_fields=["email_verified", "email_verified_at", "updated_at"])
    verification.used_at = timezone.now()
    verification.save(update_fields=["used_at", "updated_at"])
    return user


def issue_staff_invitation(*, school, email, role, invited_by, request):
    normalized_email = User.objects.normalize_email(email).casefold()
    try:
        validate_email(normalized_email)
    except DjangoValidationError as exc:
        raise ValidationError({"email": "Enter a valid email address."}) from exc
    if role not in StaffInvitation.Role.values:
        raise ValidationError({"role": "Select an allowed school staff role."})

    if SchoolMembership.objects.filter(
        school=school,
        user__email__iexact=normalized_email,
        role=role,
        is_active=True,
    ).exists():
        raise ValidationError({"email": "This person already has the invited role."})

    StaffInvitation.objects.filter(
        school=school,
        status=StaffInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(status=StaffInvitation.Status.EXPIRED)
    raw_token = secrets.token_urlsafe(32)
    try:
        invitation = StaffInvitation.objects.create(
            school=school,
            email=normalized_email,
            token_digest=token_digest(raw_token),
            intended_role=role,
            expires_at=timezone.now() + INVITATION_TTL,
            invited_by=invited_by,
        )
    except IntegrityError as exc:
        raise ValidationError(
            {"email": "A pending invitation already exists for this school and email."}
        ) from exc

    record_auth_event(
        action=AuthEvent.Action.INVITATION_CREATED,
        request=request,
        user=invited_by,
        school=school,
    )
    link = f"{settings.FRONTEND_URL}/accept-invitation?token={raw_token}"
    transaction.on_commit(
        lambda: _send_email(
            f"Invitation to join {school.name} on ScholVault",
            f"You have been invited as {invitation.get_intended_role_display()}.\n\n"
            f"Accept the invitation here:\n{link}\n\n"
            "This invitation expires in seven days.",
            normalized_email,
        )
    )
    return invitation


def issue_parent_invitation(
    *, school, email, student, relationship_type, invited_by, request
):
    normalized_email = User.objects.normalize_email(email).casefold()
    try:
        validate_email(normalized_email)
    except DjangoValidationError as exc:
        raise ValidationError({"email": "Enter a valid email address."}) from exc
    if student.school_id != school.pk:
        raise ValidationError({"student": "The student must belong to this school."})
    if relationship_type not in ParentStudentRelationship.RelationshipType.values:
        raise ValidationError({"relationship_type": "Select a valid relationship."})

    ParentRegistrationInvitation.objects.filter(
        school=school,
        status=ParentRegistrationInvitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(status=ParentRegistrationInvitation.Status.EXPIRED)
    raw_token = secrets.token_urlsafe(32)
    try:
        invitation = ParentRegistrationInvitation.objects.create(
            school=school,
            email=normalized_email,
            token_digest=token_digest(raw_token),
            student=student,
            relationship_type=relationship_type,
            expires_at=timezone.now() + INVITATION_TTL,
            invited_by=invited_by,
        )
    except IntegrityError as exc:
        raise ValidationError(
            {
                "email": (
                    "A pending parent invitation already exists for this school "
                    "and email."
                )
            }
        ) from exc

    record_auth_event(
        action=AuthEvent.Action.INVITATION_CREATED,
        request=request,
        user=invited_by,
        school=school,
    )
    link = f"{settings.FRONTEND_URL}/register?reference={raw_token}"
    transaction.on_commit(
        lambda: _send_email(
            f"Parent registration for {school.name}",
            f"You have been invited to register as a parent.\n\n"
            f"Begin registration here:\n{link}\n\n"
            "This invitation expires in seven days.",
            normalized_email,
        )
    )
    return invitation


@transaction.atomic
def resend_parent_invitation(*, school, email, invited_by, request):
    normalized_email = User.objects.normalize_email(email).casefold()
    invitation = (
        ParentRegistrationInvitation.objects.select_for_update()
        .select_related("student")
        .filter(
            school=school,
            email__iexact=normalized_email,
            status=ParentRegistrationInvitation.Status.PENDING,
        )
        .first()
    )
    if invitation is None:
        raise DjangoValidationError(
            {"email": "No pending parent invitation exists for this email."}
        )

    student = invitation.student
    relationship_type = invitation.relationship_type
    if invitation.expires_at <= timezone.now():
        invitation.status = ParentRegistrationInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
    else:
        invitation.status = ParentRegistrationInvitation.Status.CANCELED
        invitation.canceled_at = timezone.now()
        invitation.save(update_fields=["status", "canceled_at", "updated_at"])

    return issue_parent_invitation(
        school=school,
        email=normalized_email,
        student=student,
        relationship_type=relationship_type,
        invited_by=invited_by,
        request=request,
    )


@transaction.atomic
def register_parent_from_invitation(
    *, email, password, first_name, last_name, phone_number, reference, request
):
    invitation = (
        ParentRegistrationInvitation.objects.select_for_update()
        .select_related("school", "student")
        .filter(token_digest=token_digest(reference))
        .first()
    )
    if (
        invitation is None
        or invitation.status != ParentRegistrationInvitation.Status.PENDING
    ):
        raise ValidationError(
            {"reference": "This school registration reference is invalid or expired."}
        )
    if invitation.expires_at <= timezone.now():
        invitation.status = ParentRegistrationInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        return None
    if invitation.email.casefold() != email.casefold():
        raise ValidationError(
            {"reference": "This school registration reference is invalid or expired."}
        )
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError({"email": "An account with this email already exists."})

    user = User.objects.create_user(
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        phone_number=phone_number,
    )
    parent = register_parent(user=user, school=invitation.school)
    link_parent_to_student(
        parent=parent,
        student=invitation.student,
        relationship_type=invitation.relationship_type,
    )
    invitation.status = ParentRegistrationInvitation.Status.ACCEPTED
    invitation.accepted_by = user
    invitation.accepted_at = timezone.now()
    invitation.save(
        update_fields=["status", "accepted_by", "accepted_at", "updated_at"]
    )
    issue_email_verification(user)
    return user


@transaction.atomic
def accept_staff_invitation(*, raw_token, user=None, request, user_fields=None):
    invitation = (
        StaffInvitation.objects.select_for_update()
        .select_related("school", "invited_by")
        .filter(token_digest=token_digest(raw_token))
        .first()
    )
    if invitation is None or invitation.status != StaffInvitation.Status.PENDING:
        raise ValidationError({"token": "This invitation is invalid or expired."})
    if invitation.expires_at <= timezone.now():
        invitation.status = StaffInvitation.Status.EXPIRED
        invitation.save(update_fields=["status", "updated_at"])
        return None

    if user is not None:
        if user.email.casefold() != invitation.email.casefold():
            raise ValidationError({"token": "Sign in with the invited email address."})
        if not user.email_verified:
            user.email_verified = True
            user.email_verified_at = timezone.now()
            user.save(
                update_fields=["email_verified", "email_verified_at", "updated_at"]
            )
    else:
        if User.objects.filter(email__iexact=invitation.email).exists():
            raise ValidationError({"token": "Sign in with the invited email address."})
        fields = user_fields or {}
        if not all(
            field in fields for field in ("password", "first_name", "last_name")
        ):
            raise ValidationError(
                {"token": "Provide account details to accept this invitation."}
            )
        user = User.objects.create_user(
            email=invitation.email,
            password=fields["password"],
            first_name=fields["first_name"],
            last_name=fields["last_name"],
            phone_number=fields.get("phone_number", ""),
            email_verified=True,
            email_verified_at=timezone.now(),
        )

    assign_school_role(
        user=user,
        school=invitation.school,
        role=invitation.intended_role,
        actor=invitation.invited_by,
    )
    invitation.status = StaffInvitation.Status.ACCEPTED
    invitation.accepted_by = user
    invitation.accepted_at = timezone.now()
    invitation.save(
        update_fields=["status", "accepted_by", "accepted_at", "updated_at"]
    )
    record_auth_event(
        action=AuthEvent.Action.INVITATION_ACCEPTED,
        request=request,
        user=user,
        school=invitation.school,
    )
    return user


def send_password_reset(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    reset_token = default_token_generator.make_token(user)
    link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={reset_token}"
    _send_email(
        "Reset your ScholVault password",
        f"Reset your password using this link:\n\n{link}\n\n"
        "This link expires in one hour.",
        user.email,
    )


def check_password_reuse(user, raw_password):
    from django.contrib.auth.hashers import check_password

    if user.check_password(raw_password):
        raise ValidationError(
            {"new_password": "Choose a password you have not used recently."}
        )
    for history in user.password_history.order_by("-created_at")[:5]:
        if check_password(raw_password, history.password_hash):
            raise ValidationError(
                {"new_password": "Choose a password you have not used recently."}
            )


def store_current_password(user):
    PasswordHistory.objects.create(user=user, password_hash=user.password)
    old_history = user.password_history.order_by("-created_at")[5:]
    if old_history:
        PasswordHistory.objects.filter(
            pk__in=[item.pk for item in old_history]
        ).delete()


def invalidate_refresh_tokens(user):
    for token in OutstandingToken.objects.filter(user=user).iterator():
        BlacklistedToken.objects.get_or_create(token=token)
