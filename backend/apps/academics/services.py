from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.academics.models import (
    AcademicSession,
    Class,
    ClassTeacherAssignment,
    Term,
)
from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log

ACADEMIC_ADMIN_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
}


def _authorize(actor, school):
    if actor is not None and not actor.is_superuser:
        if not actor.school_memberships.filter(
            school=school,
            is_active=True,
            role__in=ACADEMIC_ADMIN_ROLES,
        ).exists():
            raise PermissionDenied("You cannot manage academic records in this school.")


@transaction.atomic
def create_academic_session(*, school, actor=None, **fields):
    _authorize(actor, school)
    session = AcademicSession(school=school, **fields)
    session.full_clean()
    session.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=session,
        new_values={
            "name": session.name,
            "start_date": session.start_date,
            "end_date": session.end_date,
        },
    )
    return session


@transaction.atomic
def set_current_academic_session(*, school, session_id, actor=None):
    _authorize(actor, school)
    session = (
        AcademicSession.objects.select_for_update()
        .for_school(school)
        .get(pk=session_id)
    )
    previous = list(
        AcademicSession.objects.select_for_update()
        .for_school(school)
        .filter(is_current=True)
    )
    for old_session in previous:
        old_session.is_current = False
        old_session.save(update_fields=["is_current", "updated_at"])
    session.is_current = True
    session.status = AcademicSession.Status.ACTIVE
    session.full_clean()
    session.save(update_fields=["is_current", "status", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=session,
        previous_values={"is_current": False},
        new_values={"is_current": True, "status": session.status},
    )
    return session


@transaction.atomic
def create_term(*, school, academic_session, actor=None, **fields):
    _authorize(actor, school)
    if academic_session.school_id != school.pk:
        raise ValidationError(
            {"academic_session": "Choose a session from the active school."}
        )
    term = Term(
        school=school,
        academic_session=academic_session,
        **fields,
    )
    term.full_clean()
    term.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=term,
        new_values={
            "name": term.name,
            "academic_session_id": str(academic_session.pk),
            "start_date": term.start_date,
            "end_date": term.end_date,
        },
    )
    return term


@transaction.atomic
def create_class(*, school, actor=None, **fields):
    _authorize(actor, school)
    school_class = Class(school=school, **fields)
    school_class.full_clean()
    school_class.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=school_class,
        new_values={"name": school_class.name, "level": school_class.level},
    )
    return school_class


@transaction.atomic
def assign_class_teacher(*, school, class_level, teacher, actor):
    _authorize(actor, school)
    assignment = ClassTeacherAssignment(
        school=school,
        class_level=class_level,
        teacher=teacher,
    )
    assignment.full_clean()
    assignment.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=assignment,
        new_values={
            "class_id": str(class_level.pk),
            "teacher_id": str(teacher.pk),
        },
    )
    return assignment


@transaction.atomic
def update_academic_session(*, school, session_id, actor, **changes):
    _authorize(actor, school)
    session = (
        AcademicSession.objects.select_for_update()
        .for_school(school)
        .get(pk=session_id)
    )
    if "is_current" in changes:
        raise ValidationError("Use the activate action to select the current session.")
    previous = {field: getattr(session, field) for field in changes}
    for field, value in changes.items():
        setattr(session, field, value)
    session.full_clean()
    session.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=session,
        previous_values=previous,
        new_values=changes,
    )
    return session


@transaction.atomic
def update_term(*, school, term_id, actor, **changes):
    _authorize(actor, school)
    term = Term.objects.select_for_update().for_school(school).get(pk=term_id)
    if "academic_session" in changes and (
        changes["academic_session"].school_id != school.pk
    ):
        raise ValidationError("The academic session must belong to this school.")
    previous = {
        field: (
            getattr(term, f"{field}_id")
            if field in {"academic_session"}
            else getattr(term, field)
        )
        for field in changes
    }
    for field, value in changes.items():
        setattr(term, field, value)
    term.full_clean()
    term.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=term,
        previous_values=previous,
        new_values={
            field: str(value.pk) if field == "academic_session" else value
            for field, value in changes.items()
        },
    )
    return term


@transaction.atomic
def update_class(*, school, class_id, actor, **changes):
    _authorize(actor, school)
    school_class = Class.objects.select_for_update().for_school(school).get(pk=class_id)
    previous = {field: getattr(school_class, field) for field in changes}
    for field, value in changes.items():
        setattr(school_class, field, value)
    school_class.full_clean()
    school_class.save()
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=school_class,
        previous_values=previous,
        new_values=changes,
    )
    return school_class


@transaction.atomic
def archive_class(*, school, class_id, actor):
    return update_class(
        school=school,
        class_id=class_id,
        actor=actor,
        is_active=False,
    )
