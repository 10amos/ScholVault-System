from django.db import models

from apps.core.models import SchoolManager, SchoolScopedModel, TimestampedUUIDModel


class School(TimestampedUUIDModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        SUSPENDED = "SUSPENDED", "Suspended"

    name = models.CharField(max_length=200)
    school_code = models.CharField(max_length=32, unique=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="Nigeria")
    logo = models.ImageField(upload_to="schools/logos/", blank=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    objects = SchoolManager()

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["status", "name"], name="school_status_name_idx")
        ]

    def __str__(self):
        return f"{self.name} ({self.school_code})"


class SchoolSettings(SchoolScopedModel):
    school = models.OneToOneField(
        School,
        on_delete=models.CASCADE,
        related_name="settings",
    )
    currency = models.CharField(max_length=3, default="NGN")
    timezone = models.CharField(max_length=64, default="Africa/Lagos")
    payment_grace_period = models.PositiveSmallIntegerField(default=0)
    notification_preferences = models.JSONField(default=dict, blank=True)
    auto_generate_admission_numbers = models.BooleanField(default=True)
    admission_number_prefix = models.CharField(max_length=20, blank=True)
    invoice_number_prefix = models.CharField(max_length=20, default="INV")
    invoice_due_days = models.PositiveSmallIntegerField(default=14)

    class Meta:
        verbose_name_plural = "school settings"

    def __str__(self):
        return f"Settings for {self.school}"
