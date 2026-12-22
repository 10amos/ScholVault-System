from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log, snapshot
from apps.schools.models import School
from apps.students.models import Student, StudentEnrollment

STUDENT_ADMIN_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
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
    if not fields.get("admission_number"):
        locked_school = School.objects.select_for_update().get(pk=school.pk)
        school_settings = locked_school.settings
        if not school_settings.auto_generate_admission_numbers:
            raise ValidationError(
                {"admission_number": "Enter an admission number for this school."}
            )
        prefix = (
            school_settings.admission_number_prefix.strip() or locked_school.school_code
        )
        prefix = f"{prefix}-"
        sequence = (
            Student.objects.filter(
                school=locked_school,
                admission_number__startswith=prefix,
            ).count()
            + 1
        )
        admission_number = f"{prefix}{sequence:06d}"
        while Student.objects.filter(
            school=locked_school,
            admission_number=admission_number,
        ).exists():
            sequence += 1
            admission_number = f"{prefix}{sequence:06d}"
        fields["admission_number"] = admission_number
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
        raise ValidationError("Only declared student profile fields may be updated.")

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
    if academic_session.school_id != student.school_id:
        raise ValidationError("The academic session must belong to this school.")
    if class_level.school_id != student.school_id:
        raise ValidationError("The class must belong to this school.")
    if student.status != Student.Status.ACTIVE:
        raise ValidationError("Only active students may be enrolled.")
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


@transaction.atomic
def transfer_student(
    *,
    student,
    class_level,
    effective_date=None,
    actor=None,
):
    _authorize(actor, student.school)
    if class_level.school_id != student.school_id:
        raise ValidationError("The class must belong to this school.")
    active = (
        StudentEnrollment.objects.select_for_update()
        .filter(student=student, status=StudentEnrollment.Status.ENROLLED)
        .first()
    )
    if active is None:
        raise ValidationError("The student has no active enrollment to transfer.")
    if active.class_level_id == class_level.pk:
        raise ValidationError("The student is already in this class.")
    transfer_date = effective_date or timezone.localdate()
    if (
        not active.academic_session.start_date
        <= transfer_date
        <= (active.academic_session.end_date)
    ):
        raise ValidationError("The transfer date must be within the academic session.")
    if transfer_date < active.enrollment_date:
        raise ValidationError("The transfer date cannot precede enrollment.")
    active.status = StudentEnrollment.Status.COMPLETED
    active.withdrawal_date = transfer_date
    active.full_clean()
    active.save(update_fields=["status", "withdrawal_date", "updated_at"])
    return enroll_student(
        student=student,
        academic_session=active.academic_session,
        class_level=class_level,
        enrollment_date=transfer_date,
        actor=actor,
    )


@transaction.atomic
def change_student_status(*, student, status, actor=None, effective_date=None):
    _authorize(actor, student.school)
    student = (
        Student.objects.select_for_update()
        .for_school(student.school)
        .get(pk=student.pk)
    )
    if status not in {Student.Status.WITHDRAWN, Student.Status.GRADUATED}:
        raise ValidationError("Unsupported student lifecycle status.")
    if student.status != Student.Status.ACTIVE:
        raise ValidationError("Only active students may be withdrawn or graduated.")
    active = (
        StudentEnrollment.objects.select_for_update()
        .filter(student=student, status=StudentEnrollment.Status.ENROLLED)
        .first()
    )
    if active:
        end_date = effective_date or timezone.localdate()
        active.status = (
            StudentEnrollment.Status.WITHDRAWN
            if status == Student.Status.WITHDRAWN
            else StudentEnrollment.Status.COMPLETED
        )
        active.withdrawal_date = end_date
        active.full_clean()
        active.save(update_fields=["status", "withdrawal_date", "updated_at"])
    previous_status = student.status
    student.status = status
    student.save(update_fields=["status", "updated_at"])
    record_audit_log(
        school=student.school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=student,
        previous_values={"status": previous_status},
        new_values={"status": status},
    )
    return student
