from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import AuthEvent, SchoolMembership, User
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log

ADMIN_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
}


def require_school_roles(user, school, roles):
    if user.is_superuser:
        return
    if not SchoolMembership.objects.filter(
        user=user,
        school=school,
        role__in=roles,
        is_active=True,
    ).exists():
        raise PermissionDenied("You do not have the required role in this school.")


@transaction.atomic
def assign_school_role(*, user, school, role, actor=None):
    if role not in SchoolMembership.Role.values:
        raise ValidationError({"role": "Select a valid school role."})

    if actor is not None:
        require_school_roles(actor, school, ADMIN_ROLES)
        if role == SchoolMembership.Role.SUPER_ADMIN and not actor.is_superuser:
            raise PermissionDenied("Only a platform superuser may assign this role.")

    membership, created = SchoolMembership.objects.select_for_update().get_or_create(
        school=school,
        user=user,
        role=role,
        defaults={"is_active": True},
    )
    was_active = membership.is_active
    if not created and not membership.is_active:
        membership.is_active = True
        membership.full_clean()
        membership.save(update_fields=["is_active", "updated_at"])

    if created or not was_active:
        record_audit_log(
            school=school,
            user=actor,
            action=AuditLog.Action.ROLE_ASSIGN,
            instance=membership,
            previous_values={} if created else {"is_active": False},
            new_values={"user_id": str(user.pk), "role": role, "is_active": True},
        )
        AuthEvent.objects.create(
            user=actor or user,
            school=school,
            action=AuthEvent.Action.ROLE_ASSIGNED,
        )
        if created:
            AuthEvent.objects.create(
                user=actor or user,
                school=school,
                action=AuthEvent.Action.MEMBERSHIP_CREATED,
            )
    return membership


@transaction.atomic
def revoke_school_membership(*, membership, actor, request=None):
    membership = SchoolMembership.objects.select_for_update().get(pk=membership.pk)
    if not membership.is_active:
        return membership
    require_school_roles(actor, membership.school, ADMIN_ROLES)
    if actor.pk == membership.user_id:
        raise PermissionDenied("You cannot revoke your own school membership.")
    if not actor.is_superuser and membership.role in {
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
    }:
        raise PermissionDenied(
            "Only a platform administrator may revoke an admin role."
        )
    if membership.role in {
        SchoolMembership.Role.SUPER_ADMIN,
        SchoolMembership.Role.SCHOOL_ADMIN,
    }:
        remaining_admins = SchoolMembership.objects.filter(
            school=membership.school,
            is_active=True,
            role__in=ADMIN_ROLES,
        ).exclude(pk=membership.pk)
        if not remaining_admins.exists():
            raise ValidationError("A school must retain an active administrator.")

    previous_values = {"is_active": True}
    membership.is_active = False
    membership.save(update_fields=["is_active", "updated_at"])
    record_audit_log(
        school=membership.school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=membership,
        previous_values=previous_values,
        new_values={
            "user_id": str(membership.user_id),
            "role": membership.role,
            "is_active": False,
        },
    )
    AuthEvent.objects.create(
        user=actor,
        school=membership.school,
        action=AuthEvent.Action.MEMBERSHIP_REVOKED,
        ip_address=request.META.get("REMOTE_ADDR") or None if request else None,
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:512] if request else "",
    )
    return membership


@transaction.atomic
def create_email_user(*, email, password=None, **fields):
    user = User.objects.create_user(email=email, password=password, **fields)
    return user
