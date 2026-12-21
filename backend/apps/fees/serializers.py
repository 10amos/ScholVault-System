from apps.core.serializers import ReadOnlyModelSerializer
from apps.fees.models import FeeCategory, FeeStructure


class FeeCategorySerializer(ReadOnlyModelSerializer):
    class Meta:
        model = FeeCategory
        fields = "__all__"


class FeeStructureSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = FeeStructure
        fields = "__all__"
