from apps.audit.models import AuditLog
from apps.core.serializers import ReadOnlyModelSerializer


class AuditLogSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = AuditLog
        fields = "__all__"
