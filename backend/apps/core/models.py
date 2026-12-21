import uuid

from django.core.exceptions import ValidationError
from django.db import models


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimestampedUUIDModel(UUIDModel):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SchoolScopedQuerySet(models.QuerySet):
    def for_school(self, school):
        if school is None:
            raise ValueError("A school is required to scope this queryset.")
        return self.filter(school=school)

    def for_user(self, user):
        if not getattr(user, "is_authenticated", False):
            return self.none()
        if user.is_superuser:
            return self.all()
        return self.filter(
            school__memberships__user=user,
            school__memberships__is_active=True,
        ).distinct()


SchoolScopedManager = models.Manager.from_queryset(SchoolScopedQuerySet)


class SchoolQuerySet(models.QuerySet):
    def for_user(self, user):
        if not getattr(user, "is_authenticated", False):
            return self.none()
        if user.is_superuser:
            return self.all()
        return self.filter(
            memberships__user=user,
            memberships__is_active=True,
        ).distinct()


SchoolManager = models.Manager.from_queryset(SchoolQuerySet)


class SchoolScopedModel(TimestampedUUIDModel):
    school = models.ForeignKey(
        "schools.School",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_records",
    )

    objects = SchoolScopedManager()

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if not self.school_id:
            return

        errors = {}
        for field in self._meta.concrete_fields:
            if not isinstance(field, models.ForeignKey) or field.name == "school":
                continue
            related = getattr(self, field.name, None)
            related_school_id = getattr(related, "school_id", None)
            if related_school_id and related_school_id != self.school_id:
                errors[field.name] = "This record must belong to the same school."
        if errors:
            raise ValidationError(errors)
