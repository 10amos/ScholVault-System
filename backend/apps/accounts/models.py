from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from apps.core.models import SchoolScopedModel, TimestampedUUIDModel


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).casefold()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("email_verified", True)
        extra_fields.setdefault("email_verified_at", timezone.now())
        if extra_fields["is_staff"] is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields["is_superuser"] is not True:
            raise ValueError("A superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(TimestampedUUIDModel, AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=30, blank=True)
    profile_photo = models.ImageField(upload_to="users/profiles/", blank=True)
    email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        ordering = ["email"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="accounts_user_email_ci_unique",
            ),
        ]

    def __str__(self):
        return self.email


class EmailVerificationToken(TimestampedUUIDModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_verification_tokens",
    )
    token_digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "expires_at"])]


class PasswordHistory(TimestampedUUIDModel):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_history",
    )
    password_hash = models.CharField(max_length=128)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]


class AuthEvent(TimestampedUUIDModel):
    class Action(models.TextChoices):
        LOGIN_SUCCESS = "LOGIN_SUCCESS", "Successful login"
        LOGIN_FAILURE = "LOGIN_FAILURE", "Failed login"
        LOGOUT = "LOGOUT", "Logout"
        EMAIL_VERIFIED = "EMAIL_VERIFIED", "Email verified"
        PASSWORD_RESET_REQUEST = "PASSWORD_RESET_REQUEST", "Password reset requested"
        PASSWORD_RESET = "PASSWORD_RESET", "Password reset"
        PASSWORD_CHANGED = "PASSWORD_CHANGED", "Password changed"
        INVITATION_CREATED = "INVITATION_CREATED", "Invitation created"
        INVITATION_ACCEPTED = "INVITATION_ACCEPTED", "Invitation accepted"
        INVITATION_CANCELED = "INVITATION_CANCELED", "Invitation canceled"
        ROLE_ASSIGNED = "ROLE_ASSIGNED", "Role assigned"
        MEMBERSHIP_CREATED = "MEMBERSHIP_CREATED", "Membership created"
        MEMBERSHIP_REVOKED = "MEMBERSHIP_REVOKED", "Membership revoked"
        ACCOUNT_SUSPENDED = "ACCOUNT_SUSPENDED", "Account suspended"
        ACCOUNT_REACTIVATED = "ACCOUNT_REACTIVATED", "Account reactivated"
        SCHOOL_SUSPENDED = "SCHOOL_SUSPENDED", "School suspended"
        SCHOOL_REACTIVATED = "SCHOOL_REACTIVATED", "School reactivated"

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="authentication_events",
        null=True,
        blank=True,
    )
    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="authentication_events",
        null=True,
        blank=True,
    )
    action = models.CharField(max_length=32, choices=Action.choices)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["school", "-created_at"]),
        ]


class InvitationBase(TimestampedUUIDModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        CANCELED = "CANCELED", "Canceled"
        EXPIRED = "EXPIRED", "Expired"

    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_invitations",
    )
    email = models.EmailField()
    token_digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    invited_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_sent",
    )
    accepted_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_accepted",
        null=True,
        blank=True,
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    canceled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True
        indexes = [
            models.Index(fields=["school", "email", "status"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    def expire_if_needed(self):
        if self.status == self.Status.PENDING and self.expires_at <= timezone.now():
            self.status = self.Status.EXPIRED
            self.save(update_fields=["status", "updated_at"])
        return self.status == self.Status.PENDING


class StaffInvitation(InvitationBase):
    class Role(models.TextChoices):
        SCHOOL_ADMIN = "SCHOOL_ADMIN", "School admin"
        SCHOOL_ACCOUNTANT = "SCHOOL_ACCOUNTANT", "School accountant"
        TEACHER = "TEACHER", "Teacher"

    intended_role = models.CharField(max_length=24, choices=Role.choices)

    class Meta(InvitationBase.Meta):
        constraints = [
            models.UniqueConstraint(
                "school",
                Lower("email"),
                condition=Q(status="PENDING"),
                name="acc_staff_inv_pending_uq",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=["PENDING", "ACCEPTED", "CANCELED", "EXPIRED"],
                    intended_role__in=[
                        "SCHOOL_ADMIN",
                        "SCHOOL_ACCOUNTANT",
                        "TEACHER",
                    ],
                ),
                name="acc_staff_inv_values_valid",
            ),
        ]


class ParentRegistrationInvitation(InvitationBase):
    class RelationshipType(models.TextChoices):
        FATHER = "FATHER", "Father"
        MOTHER = "MOTHER", "Mother"
        GUARDIAN = "GUARDIAN", "Guardian"
        OTHER = "OTHER", "Other"

    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="parent_registration_invitations",
    )
    relationship_type = models.CharField(
        max_length=10,
        choices=RelationshipType.choices,
        default=RelationshipType.GUARDIAN,
    )

    class Meta(InvitationBase.Meta):
        constraints = [
            models.UniqueConstraint(
                "school",
                Lower("email"),
                condition=Q(status="PENDING"),
                name="acc_parent_inv_pending_uq",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=["PENDING", "ACCEPTED", "CANCELED", "EXPIRED"],
                    relationship_type__in=["FATHER", "MOTHER", "GUARDIAN", "OTHER"],
                ),
                name="acc_parent_inv_values_valid",
            ),
        ]


class SchoolMembership(SchoolScopedModel):
    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super admin"
        SCHOOL_ADMIN = "SCHOOL_ADMIN", "School admin"
        SCHOOL_ACCOUNTANT = "SCHOOL_ACCOUNTANT", "School accountant"
        TEACHER = "TEACHER", "Teacher"
        PARENT = "PARENT", "Parent"

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="school_memberships",
    )
    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="memberships",
    )
    role = models.CharField(max_length=24, choices=Role.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["school_id", "user_id", "role"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "user", "role"],
                name="accounts_unique_school_user_role",
            ),
            models.CheckConstraint(
                condition=Q(
                    role__in=[
                        "SUPER_ADMIN",
                        "SCHOOL_ADMIN",
                        "SCHOOL_ACCOUNTANT",
                        "TEACHER",
                        "PARENT",
                    ]
                ),
                name="accounts_school_role_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_active"],
                name="accounts_user_active_idx",
            ),
            models.Index(
                fields=["school", "role", "is_active"],
                name="accounts_school_role_idx",
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.school} ({self.get_role_display()})"
