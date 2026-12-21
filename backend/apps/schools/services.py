from django.core.exceptions import PermissionDenied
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
        raise ValueError("Only declared school configuration fields may be updated.")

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
