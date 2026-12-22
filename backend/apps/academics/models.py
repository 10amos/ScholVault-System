from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q, Value

from apps.core.models import SchoolScopedModel


def inclusive_date_range(start, end):
    return Func(
        F(start),
        F(end),
        Value("[]"),
        function="daterange",
        output_field=DateRangeField(),
    )


class AcademicSession(SchoolScopedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        ARCHIVED = "ARCHIVED", "Archived"

    name = models.CharField(max_length=32)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="academics_unique_school_session",
            ),
            models.UniqueConstraint(
                fields=["school"],
                condition=Q(is_current=True),
                name="academics_one_current_session",
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="academics_session_dates_valid",
            ),
            models.CheckConstraint(
                condition=Q(is_current=False) | Q(status="ACTIVE"),
                name="academics_current_session_active",
            ),
            ExclusionConstraint(
                name="academics_no_overlapping_sessions",
                expressions=[
                    ("school", RangeOperators.EQUAL),
                    (
                        inclusive_date_range("start_date", "end_date"),
                        RangeOperators.OVERLAPS,
                    ),
                ],
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "status", "start_date"],
                name="academics_session_scope_idx",
            ),
        ]

    def __str__(self):
        return f"{self.school}: {self.name}"


class Term(SchoolScopedModel):
    class Status(models.TextChoices):
        PLANNED = "PLANNED", "Planned"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        ARCHIVED = "ARCHIVED", "Archived"

    academic_session = models.ForeignKey(
        AcademicSession,
        on_delete=models.PROTECT,
        related_name="terms",
    )
    name = models.CharField(max_length=32)
    start_date = models.DateField()
    end_date = models.DateField()
    fee_collection_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PLANNED,
    )

    class Meta:
        ordering = ["start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "academic_session", "name"],
                name="academics_unique_session_term",
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="academics_term_dates_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(fee_collection_date__isnull=True)
                    | Q(
                        fee_collection_date__gte=F("start_date"),
                        fee_collection_date__lte=F("end_date"),
                    )
                ),
                name="academics_fee_date_within_term",
            ),
            ExclusionConstraint(
                name="academics_no_overlapping_terms",
                expressions=[
                    ("academic_session", RangeOperators.EQUAL),
                    (
                        inclusive_date_range("start_date", "end_date"),
                        RangeOperators.OVERLAPS,
                    ),
                ],
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "academic_session", "status"],
                name="academics_term_scope_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.academic_session_id or not self.start_date or not self.end_date:
            return
        if (
            self.start_date < self.academic_session.start_date
            or self.end_date > self.academic_session.end_date
        ):
            raise ValidationError("Term dates must fall within the academic session.")

    def __str__(self):
        return f"{self.academic_session} - {self.name}"


class Class(SchoolScopedModel):
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=255, blank=True)
    level = models.PositiveSmallIntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["school_id", "level", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="academics_unique_school_class",
            ),
        ]

    def __str__(self):
        return f"{self.name} (Level {self.level})"


class ClassTeacherAssignment(SchoolScopedModel):
    class_level = models.ForeignKey(
        Class,
        on_delete=models.PROTECT,
        related_name="teacher_assignments",
    )
    teacher = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="class_assignments",
    )

    class Meta:
        ordering = ["school_id", "class_level_id", "teacher_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "class_level", "teacher"],
                name="academics_unique_class_teacher",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "teacher"],
                name="academics_teacher_scope_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if self.class_level_id and self.class_level.school_id != self.school_id:
            raise ValidationError(
                {"class_level": "The class must belong to this school."}
            )
        if (
            self.teacher_id
            and not self.teacher.school_memberships.filter(
                school_id=self.school_id,
                role="TEACHER",
                is_active=True,
            ).exists()
        ):
            raise ValidationError(
                {"teacher": "The user must have an active teacher membership."}
            )

    def __str__(self):
        return f"{self.teacher} - {self.class_level}"
