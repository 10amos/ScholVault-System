from django.db import models
from django.db.models import Q

from apps.core.models import SchoolScopedModel


class Parent(SchoolScopedModel):
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="parent_profiles",
    )
    occupation = models.CharField(max_length=150, blank=True)
    residential_address = models.CharField(max_length=255, blank=True)
    emergency_contact = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ["user__last_name", "user__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "user"],
                name="parents_unique_school_user",
            ),
        ]
        indexes = [
            models.Index(fields=["school", "user"], name="parents_school_user_idx"),
        ]

    def __str__(self):
        return f"Parent: {self.user}"


class ParentStudentRelationship(SchoolScopedModel):
    class RelationshipType(models.TextChoices):
        FATHER = "FATHER", "Father"
        MOTHER = "MOTHER", "Mother"
        GUARDIAN = "GUARDIAN", "Guardian"
        OTHER = "OTHER", "Other"

    parent = models.ForeignKey(
        Parent,
        on_delete=models.PROTECT,
        related_name="student_relationships",
    )
    student = models.ForeignKey(
        "students.Student",
        on_delete=models.PROTECT,
        related_name="parent_relationships",
    )
    relationship_type = models.CharField(
        max_length=10,
        choices=RelationshipType.choices,
        default=RelationshipType.GUARDIAN,
    )
    is_primary_contact = models.BooleanField(default=False)
    can_receive_notifications = models.BooleanField(default=True)

    class Meta:
        ordering = ["student_id", "parent_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "parent", "student"],
                name="parents_unique_parent_student",
            ),
            models.UniqueConstraint(
                fields=["school", "student"],
                condition=Q(is_primary_contact=True),
                name="parents_one_primary_contact",
            ),
        ]
        indexes = [
            models.Index(
                fields=["school", "student", "can_receive_notifications"],
                name="parent_student_notify_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.parent} - {self.student} ({self.get_relationship_type_display()})"
        )
