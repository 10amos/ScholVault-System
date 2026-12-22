from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.schools.models import School, SchoolSettings


@transaction.atomic
def create_school(*, name, school_code, settings=None, actor=None, **school_fields):
    if actor is not None and not actor.is_superuser:
        raise PermissionDenied("Only a platform superuser may create schools.")
    school = School(
        name=name,
        school_code=school_code,
        **school_fields,
    )
    school.full_clean()
    school.save()

    school_settings = SchoolSettings(
        school=school,
        **(settings or {}),
    )
    school_settings.full_clean()
    school_settings.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=school,
        new_values={
            "name": school.name,
            "school_code": school.school_code,
            "status": school.status,
        },
    )
    return school


@transaction.atomic
def update_school(school_id, *, actor, **changes):
    school = School.objects.select_for_update().get(pk=school_id)
    if (
        not actor.is_superuser
        and not SchoolMembership.objects.filter(
            user=actor,
            school=school,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ],
        ).exists()
    ):
        raise PermissionDenied("You cannot update this school's configuration.")
    allowed_fields = {
        "name",
        "email",
        "phone_number",
        "address",
        "city",
        "state",
        "country",
        "status",
        "logo",
    }
    if not changes or changes.keys() - allowed_fields:
        raise ValidationError(
            "Only declared school configuration fields may be updated."
        )

    previous = {field: getattr(school, field) for field in changes}
    for field, value in changes.items():
        setattr(school, field, value)
    school.full_clean()
    school.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=school,
        previous_values=previous,
        new_values=changes,
    )
    return school


@transaction.atomic
def update_school_settings(*, school, actor, **changes):
    if (
        not SchoolMembership.objects.filter(
            user=actor,
            school=school,
            is_active=True,
            role__in=[
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
            ],
        ).exists()
        and not actor.is_superuser
    ):
        raise PermissionDenied("You cannot update this school's settings.")
    settings_record = SchoolSettings.objects.select_for_update().get(school=school)
    if not changes or changes.keys() - {
        "currency",
        "timezone",
        "payment_grace_period",
        "notification_preferences",
        "auto_generate_admission_numbers",
        "admission_number_prefix",
        "invoice_number_prefix",
        "invoice_due_days",
    }:
        raise ValidationError("Only declared school settings may be updated.")
    previous = {field: getattr(settings_record, field) for field in changes}
    for field, value in changes.items():
        setattr(settings_record, field, value)
    settings_record.full_clean()
    settings_record.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=settings_record,
        previous_values=previous,
        new_values=changes,
    )
    return settings_record
