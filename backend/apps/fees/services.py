from datetime import date, timedelta

from django.core.exceptions import PermissionDenied, ValidationError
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
def update_fee_category(*, category_id, school, actor, **changes):
    _authorize(actor, school)
    category = (
        FeeCategory.objects.select_for_update().for_school(school).get(pk=category_id)
    )
    allowed = {"name", "description", "is_active"}
    if not changes or changes.keys() - allowed:
        raise ValidationError("Only declared fee category fields may be updated.")
    previous = {field: getattr(category, field) for field in changes}
    for field, value in changes.items():
        setattr(category, field, value)
    category.full_clean()
    category.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=category,
        previous_values=previous,
        new_values=changes,
    )
    return category


@transaction.atomic
def revise_fee_structure(
    *,
    structure_id,
    school,
    effective_from,
    actor=None,
    **changes,
):
    _authorize(actor, school)
    previous = (
        FeeStructure.objects.select_for_update().for_school(school).get(pk=structure_id)
    )
    if effective_from <= previous.effective_from:
        raise ValidationError("A revised fee must take effect after the existing fee.")
    if previous.effective_until and previous.effective_until < effective_from:
        raise ValidationError(
            "The existing fee does not cover the requested revision date."
        )

    allowed = {
        "academic_session",
        "term",
        "class_level",
        "fee_category",
        "amount",
        "is_mandatory",
    }
    if changes.keys() - allowed:
        raise ValidationError("Unsupported fee structure revision fields.")
    before = {
        field: (
            getattr(previous, f"{field}_id")
            if field
            in {
                "academic_session",
                "term",
                "class_level",
                "fee_category",
            }
            else getattr(previous, field)
        )
        for field in allowed.intersection(changes)
    }
    previous.effective_until = effective_from - timedelta(days=1)
    previous.full_clean()
    previous.save(update_fields=["effective_until", "updated_at"])

    revised = FeeStructure(
        school=school,
        academic_session=changes.get("academic_session", previous.academic_session),
        term=changes.get("term", previous.term),
        class_level=changes.get("class_level", previous.class_level),
        fee_category=changes.get("fee_category", previous.fee_category),
        amount=changes.get("amount", previous.amount),
        is_mandatory=changes.get("is_mandatory", previous.is_mandatory),
        effective_from=effective_from,
        effective_until=None,
        is_active=True,
    )
    revised.full_clean()
    revised.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=revised,
        previous_values=before,
        new_values={
            "amount": revised.amount,
            "effective_from": effective_from,
            **{
                field: str(getattr(revised, f"{field}_id"))
                for field in (
                    "academic_session",
                    "term",
                    "class_level",
                    "fee_category",
                )
                if field in changes
            },
            **(
                {"is_mandatory": revised.is_mandatory}
                if "is_mandatory" in changes
                else {}
            ),
        },
    )
    return revised


@transaction.atomic
def archive_fee_structure(*, structure_id, school, actor, archived_on=None):
    _authorize(actor, school)
    structure = (
        FeeStructure.objects.select_for_update().for_school(school).get(pk=structure_id)
    )
    if not structure.is_active:
        return structure
    archive_date = archived_on or date.today()
    if archive_date < structure.effective_from:
        archive_date = structure.effective_from
    structure.is_active = False
    structure.effective_until = min(
        structure.effective_until or archive_date,
        archive_date,
    )
    structure.full_clean()
    structure.save(update_fields=["is_active", "effective_until", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=structure,
        previous_values={"is_active": True},
        new_values={
            "is_active": False,
            "effective_until": structure.effective_until,
        },
    )
    return structure
