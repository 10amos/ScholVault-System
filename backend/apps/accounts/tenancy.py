from uuid import UUID

from django.conf import settings
from django.core.exceptions import PermissionDenied

from apps.accounts.models import SchoolMembership
from apps.schools.models import School


def get_active_school(request, *, required=True):
    if hasattr(request, "_scholvault_active_school"):
        school = request._scholvault_active_school
        if required and school is None and not request.user.is_superuser:
            raise PermissionDenied("Select an active school before continuing.")
        return school

    user = request.user
    if not user.is_authenticated:
        raise PermissionDenied("Authentication is required.")

    school_id = request.COOKIES.get(settings.JWT_ACTIVE_SCHOOL_COOKIE_NAME)
    if school_id:
        try:
            school_id = UUID(school_id)
        except (TypeError, ValueError) as exc:
            raise PermissionDenied("The active school is invalid.") from exc
        if user.is_superuser:
            school = School.objects.filter(pk=school_id).first()
        else:
            membership = (
                SchoolMembership.objects.select_related("school")
                .filter(user=user, school_id=school_id, is_active=True)
                .first()
            )
            school = membership.school if membership else None
        if school is None:
            raise PermissionDenied("The active school is not an active membership.")
        if not user.is_superuser and school.status != School.Status.ACTIVE:
            raise PermissionDenied("This school is not currently active.")
        request._scholvault_active_school = school
        return school

    if user.is_superuser:
        request._scholvault_active_school = None
        return None

    memberships = (
        SchoolMembership.objects.filter(user=user, is_active=True)
        .values_list("school_id", flat=True)
        .distinct()[:2]
    )
    school_ids = list(memberships)
    if len(school_ids) == 1:
        school = School.objects.get(pk=school_ids[0])
        if school.status != School.Status.ACTIVE:
            if required:
                raise PermissionDenied("This school is not currently active.")
            request._scholvault_active_school = None
            return None
        request._scholvault_active_school = school
        return school
    if len(school_ids) > 1:
        if required:
            raise PermissionDenied("Select an active school before continuing.")
        request._scholvault_active_school = None
        return None
    if required:
        raise PermissionDenied("An active school membership is required.")
    return None


def active_school_roles(request, school=None):
    school = school or get_active_school(request)
    if school is None:
        return set()
    return set(
        SchoolMembership.objects.filter(
            user=request.user,
            school=school,
            is_active=True,
        ).values_list("role", flat=True)
    )
