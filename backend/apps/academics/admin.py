from django.contrib import admin

from apps.academics.models import (
    AcademicSession,
    Class,
    ClassTeacherAssignment,
    Term,
)
from apps.core.admin import TenantScopedAdmin


@admin.register(AcademicSession)
class AcademicSessionAdmin(TenantScopedAdmin):
    list_display = ("name", "school", "start_date", "end_date", "is_current", "status")
    list_filter = ("school", "status", "is_current")
    search_fields = ("name", "school__name")
    autocomplete_fields = ("school",)


@admin.register(Term)
class TermAdmin(TenantScopedAdmin):
    list_display = (
        "name",
        "school",
        "academic_session",
        "start_date",
        "end_date",
        "status",
    )
    list_filter = ("school", "academic_session", "status")
    search_fields = ("name", "academic_session__name")
    autocomplete_fields = ("school", "academic_session")


@admin.register(Class)
class ClassAdmin(TenantScopedAdmin):
    list_display = ("name", "school", "level")
    list_filter = ("school", "level")
    search_fields = ("name", "school__name")
    autocomplete_fields = ("school",)


@admin.register(ClassTeacherAssignment)
class ClassTeacherAssignmentAdmin(TenantScopedAdmin):
    list_display = ("teacher", "class_level", "school", "created_at")
    list_filter = ("school", "class_level")
    search_fields = ("teacher__email", "teacher__first_name", "class_level__name")
    autocomplete_fields = ("school", "class_level", "teacher")
