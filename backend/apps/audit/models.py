from django.core.serializers.json import DjangoJSONEncoder
from django.db import models

from apps.core.models import SchoolScopedModel


class AuditLog(SchoolScopedModel):
    class Action(models.TextChoices):
        CREATE = "CREATE", "Create"
        UPDATE = "UPDATE", "Update"
        CANCEL = "CANCEL", "Cancel"
        ROLE_ASSIGN = "ROLE_ASSIGN", "Role assignment"

    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="audit_events",
        null=True,
        blank=True,
    )
    action = models.CharField(max_length=16, choices=Action.choices)
    entity_type = models.CharField(max_length=100)
    entity_id = models.UUIDField()
    previous_values = models.JSONField(default=dict, encoder=DjangoJSONEncoder)
    new_values = models.JSONField(default=dict, encoder=DjangoJSONEncoder)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["school", "-created_at"],
                name="audit_school_created_idx",
            ),
            models.Index(
                fields=["school", "entity_type", "entity_id"],
                name="audit_entity_lookup_idx",
            ),
            models.Index(
                fields=["school", "user", "-created_at"],
                name="audit_user_history_idx",
            ),
        ]

    def __str__(self):
        return f"{self.action} {self.entity_type} {self.entity_id}"
