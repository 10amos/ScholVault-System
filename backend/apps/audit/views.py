from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from apps.core.permissions import IsSchoolAdministrator
from apps.core.views import TenantScopedReadOnlyViewSet


class AuditLogViewSet(TenantScopedReadOnlyViewSet):
    queryset = AuditLog.objects.select_related("school", "user")
    serializer_class = AuditLogSerializer
    permission_classes = [IsSchoolAdministrator]
