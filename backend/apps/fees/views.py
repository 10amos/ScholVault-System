from apps.core.permissions import IsFinancialStaff
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.fees.models import FeeCategory, FeeStructure
from apps.fees.serializers import FeeCategorySerializer, FeeStructureSerializer


class FeeCategoryViewSet(TenantScopedReadOnlyViewSet):
    queryset = FeeCategory.objects.select_related("school")
    serializer_class = FeeCategorySerializer
    permission_classes = [IsFinancialStaff]


class FeeStructureViewSet(TenantScopedReadOnlyViewSet):
    queryset = FeeStructure.objects.select_related(
        "school",
        "academic_session",
        "term",
        "class_level",
        "fee_category",
    )
    serializer_class = FeeStructureSerializer
    permission_classes = [IsFinancialStaff]
