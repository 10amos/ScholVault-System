from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from apps.core.models import SchoolScopedModel


class Student(SchoolScopedModel):
    class Gender(models.TextChoices):
        FEMALE = "FEMALE", "Female"
        MALE = "MALE", "Male"
        OTHER = "OTHER", "Other"
        NOT_SPECIFIED = "NOT_SPECIFIED", "Prefer not to say"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        GRADUATED = "GRADUATED", "Graduated"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    admission_number = models.CharField(max_length=40)
    first_name = models.CharField(max_length=150)
    middle_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    gender = models.CharField(
        max_length=16,
        choices=Gender.choices,
        default=Gender.NOT_SPECIFIED,
    )
    profile_photo = models.ImageField(
        upload_to="students/profiles/",
        blank=True,
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    class Meta:
        ordering = ["school_id", "last_name", "first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "admission_number"],
                name="students_unique_school_admission",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "last_name"],
                name="student_school_status_idx",
            ),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.admission_number})"


class StudentEnrollment(SchoolScopedModel):
    class Status(models.TextChoices):
        ENROLLED = "ENROLLED", "Enrolled"
        COMPLETED = "COMPLETED", "Completed"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    student = models.ForeignKey(
        Student,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    academic_session = models.ForeignKey(
        "academics.AcademicSession",
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    class_level = models.ForeignKey(
        "academics.Class",
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    enrollment_date = models.DateField()
    withdrawal_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ENROLLED,
    )

    class Meta:
        ordering = ["-enrollment_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "academic_session"],
                condition=Q(status="ENROLLED"),
                name="students_one_session_enrollment",
            ),
            models.UniqueConstraint(
                fields=["student"],
                condition=Q(status="ENROLLED"),
                name="students_one_active_enrollment",
            ),
            models.CheckConstraint(
                condition=(
                    Q(withdrawal_date__isnull=True)
                    | Q(withdrawal_date__gte=models.F("enrollment_date"))
                ),
                name="students_enrollment_dates_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "academic_session", "status"],
                name="students_enrollment_scope_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.academic_session_id or not self.enrollment_date:
            return
        session = self.academic_session
        if not session.start_date <= self.enrollment_date <= session.end_date:
            raise ValidationError(
                {"enrollment_date": "Enrollment must fall within its academic session."}
            )
        if self.withdrawal_date and not (
            session.start_date <= self.withdrawal_date <= session.end_date
        ):
            raise ValidationError(
                {"withdrawal_date": "Withdrawal must fall within its academic session."}
            )

    def __str__(self):
        return f"{self.student} - {self.academic_session}"
