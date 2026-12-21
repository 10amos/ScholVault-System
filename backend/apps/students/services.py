from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log, snapshot
from apps.students.models import Student, StudentEnrollment

STUDENT_ADMIN_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.SCHOOL_ACCOUNTANT,
}


def _authorize(actor, school):
    if actor is not None and not actor.is_superuser:
        if not actor.school_memberships.filter(
            school=school,
            is_active=True,
            role__in=STUDENT_ADMIN_ROLES,
        ).exists():
            raise PermissionDenied("You cannot manage students in this school.")


@transaction.atomic
def register_student(*, school, actor=None, **fields):
    _authorize(actor, school)
    student = Student(school=school, **fields)
    student.full_clean()
    student.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=student,
        new_values=snapshot(
            student,
            ("admission_number", "first_name", "middle_name", "last_name", "status"),
        ),
    )
    return student


@transaction.atomic
def update_student(*, school, student_id, actor=None, **changes):
    _authorize(actor, school)
    allowed_fields = {
        "admission_number",
        "first_name",
        "middle_name",
        "last_name",
        "date_of_birth",
        "gender",
        "profile_photo",
        "status",
    }
    if not changes or changes.keys() - allowed_fields:
        raise ValueError("Only declared student profile fields may be updated.")

    student = Student.objects.select_for_update().for_school(school).get(pk=student_id)
    before = snapshot(student, changes)
    for field, value in changes.items():
        setattr(student, field, value)
    student.full_clean()
    student.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=student,
        previous_values=before,
        new_values=snapshot(student, changes),
    )
    return student


@transaction.atomic
def enroll_student(
    *,
    student,
    academic_session,
    class_level,
    enrollment_date,
    actor=None,
):
    _authorize(actor, student.school)
    enrollment = StudentEnrollment(
        school=student.school,
        student=student,
        academic_session=academic_session,
        class_level=class_level,
        enrollment_date=enrollment_date,
    )
    enrollment.full_clean()
    enrollment.save()
    record_audit_log(
        school=student.school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=enrollment,
        new_values={
            "student_id": str(student.pk),
            "academic_session_id": str(academic_session.pk),
            "class_id": str(class_level.pk),
        },
    )
    return enrollment
