from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q, Value

from apps.core.models import SchoolScopedModel


def effective_date_range():
    return Func(
        F("effective_from"),
        F("effective_until"),
        Value("[]"),
        function="daterange",
        output_field=DateRangeField(),
    )


class FeeCategory(SchoolScopedModel):
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["school_id", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "name"],
                name="fees_unique_school_category",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "is_active", "name"],
                name="fees_category_active_idx",
            ),
        ]

    def __str__(self):
        return self.name


class FeeStructure(SchoolScopedModel):
    academic_session = models.ForeignKey(
        "academics.AcademicSession",
        on_delete=models.PROTECT,
        related_name="fee_structures",
    )
    term = models.ForeignKey(
        "academics.Term",
        on_delete=models.PROTECT,
        related_name="fee_structures",
    )
    class_level = models.ForeignKey(
        "academics.Class",
        on_delete=models.PROTECT,
        related_name="fee_structures",
    )
    fee_category = models.ForeignKey(
        FeeCategory,
        on_delete=models.PROTECT,
        related_name="fee_structures",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_mandatory = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    effective_from = models.DateField()
    effective_until = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["school_id", "academic_session_id", "term_id", "class_level_id"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "school",
                    "academic_session",
                    "term",
                    "class_level",
                    "fee_category",
                    "effective_from",
                ],
                name="fees_unique_scope_effective_from",
            ),
            models.CheckConstraint(
                condition=Q(amount__gte=0),
                name="fees_amount_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(effective_until__isnull=True)
                    | Q(effective_until__gte=F("effective_from"))
                ),
                name="fees_effective_dates_valid",
            ),
            ExclusionConstraint(
                name="fees_no_overlapping_scope_periods",
                expressions=[
                    ("school", RangeOperators.EQUAL),
                    ("academic_session", RangeOperators.EQUAL),
                    ("term", RangeOperators.EQUAL),
                    ("class_level", RangeOperators.EQUAL),
                    ("fee_category", RangeOperators.EQUAL),
                    (effective_date_range(), RangeOperators.OVERLAPS),
                ],
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "academic_session", "term", "class_level"],
                name="fees_structure_lookup_idx",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.term_id or not self.academic_session_id:
            return
        if self.term.academic_session_id != self.academic_session_id:
            raise ValidationError(
                {"term": "The term must belong to the selected academic session."}
            )
        if (self.effective_from and self.effective_from < self.term.start_date) or (
            self.effective_until and self.effective_until > self.term.end_date
        ):
            raise ValidationError(
                "Fee effective dates must fall within the selected term."
            )

    def __str__(self):
        return f"{self.fee_category}: {self.amount} {self.school}"
