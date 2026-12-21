from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.students.models import Student, StudentEnrollment


@admin.register(Student)
class StudentAdmin(TenantScopedAdmin):
    list_display = (
        "admission_number",
        "first_name",
        "last_name",
        "school",
        "status",
    )
    list_filter = ("school", "status", "gender")
    search_fields = ("admission_number", "first_name", "last_name")
    autocomplete_fields = ("school",)


@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(TenantScopedAdmin):
    list_display = (
        "student",
        "academic_session",
        "class_level",
        "enrollment_date",
        "status",
    )
    list_filter = ("school", "academic_session", "class_level", "status")
    search_fields = (
        "student__admission_number",
        "student__first_name",
        "student__last_name",
    )
    autocomplete_fields = ("school", "student", "academic_session", "class_level")
