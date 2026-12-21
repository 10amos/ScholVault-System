from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.fees.models import FeeCategory, FeeStructure

FEE_ADMIN_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.SCHOOL_ACCOUNTANT,
}


def _authorize(actor, school):
    if actor is not None and not actor.is_superuser:
        if not actor.school_memberships.filter(
            school=school,
            is_active=True,
            role__in=FEE_ADMIN_ROLES,
        ).exists():
            raise PermissionDenied("You cannot manage fees in this school.")


@transaction.atomic
def create_fee_category(*, school, actor=None, **fields):
    _authorize(actor, school)
    category = FeeCategory(school=school, **fields)
    category.full_clean()
    category.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=category,
        new_values={"name": category.name, "is_active": category.is_active},
    )
    return category


@transaction.atomic
def create_fee_structure(*, school, actor=None, **fields):
    _authorize(actor, school)
    structure = FeeStructure(school=school, **fields)
    structure.full_clean()
    structure.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=structure,
        new_values={
            "amount": structure.amount,
            "fee_category_id": str(structure.fee_category_id),
            "effective_from": structure.effective_from,
            "effective_until": structure.effective_until,
        },
    )
    return structure


@transaction.atomic
def revise_fee_structure(*, structure_id, school, amount, effective_from, actor=None):
    _authorize(actor, school)
    previous = (
        FeeStructure.objects.select_for_update().for_school(school).get(pk=structure_id)
    )
    if effective_from <= previous.effective_from:
        raise ValueError("A revised fee must take effect after the existing fee.")
    if previous.effective_until and previous.effective_until < effective_from:
        raise ValueError("The existing fee does not cover the requested revision date.")

    before = {
        "amount": previous.amount,
        "effective_until": previous.effective_until,
    }
    previous.effective_until = effective_from - timedelta(days=1)
    previous.full_clean()
    previous.save(update_fields=["effective_until", "updated_at"])

    revised = FeeStructure(
        school=school,
        academic_session=previous.academic_session,
        term=previous.term,
        class_level=previous.class_level,
        fee_category=previous.fee_category,
        amount=amount,
        is_mandatory=previous.is_mandatory,
        effective_from=effective_from,
        effective_until=None,
    )
    revised.full_clean()
    revised.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=revised,
        previous_values=before,
        new_values={"amount": revised.amount, "effective_from": effective_from},
    )
    return revised
