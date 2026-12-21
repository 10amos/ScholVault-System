from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import SchoolMembership
from apps.accounts.services import assign_school_role
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.parents.models import Parent, ParentStudentRelationship


@transaction.atomic
def register_parent(*, user, school, actor=None, **fields):
    if actor is not None and not actor.is_superuser:
        if not actor.school_memberships.filter(
            school=school,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ],
        ).exists():
            raise PermissionDenied("You cannot manage parents in this school.")

    parent = Parent(school=school, user=user, **fields)
    parent.full_clean()
    assign_school_role(
        user=user,
        school=school,
        role=SchoolMembership.Role.PARENT,
        actor=actor,
    )
    parent.save()
    record_audit_log(
        school=school,
        user=actor or user,
        action=AuditLog.Action.CREATE,
        instance=parent,
        new_values={"user_id": str(user.pk)},
    )
    return parent


@transaction.atomic
def link_parent_to_student(
    *,
    parent,
    student,
    relationship_type,
    is_primary_contact=False,
    can_receive_notifications=True,
    actor=None,
):
    if parent.school_id != student.school_id:
        raise ValidationError("A parent and student must belong to the same school.")
    if actor is not None and not actor.is_superuser:
        if not actor.school_memberships.filter(
            school=parent.school,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ],
        ).exists():
            raise PermissionDenied(
                "You cannot link parents and students in this school."
            )

    relationship = ParentStudentRelationship(
        school=parent.school,
        parent=parent,
        student=student,
        relationship_type=relationship_type,
        is_primary_contact=is_primary_contact,
        can_receive_notifications=can_receive_notifications,
    )
    relationship.full_clean()
    relationship.save()
    record_audit_log(
        school=parent.school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=relationship,
        new_values={
            "parent_id": str(parent.pk),
            "student_id": str(student.pk),
            "relationship_type": relationship_type,
        },
    )
    return relationship
