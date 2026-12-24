from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.fees.models import FeeCategory, FeeStructure


class FeeCategorySerializer(ReadOnlyModelSerializer):
    class Meta:
        model = FeeCategory
        fields = "__all__"


class FeeCategoryWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeCategory
        exclude = ("school",)
        read_only_fields = ("id", "created_at", "updated_at")


class FeeStructureSerializer(ReadOnlyModelSerializer):
    academic_session_name = serializers.CharField(
        source="academic_session.name",
        read_only=True,
    )
    term_name = serializers.CharField(source="term.name", read_only=True)
    class_level_name = serializers.CharField(
        source="class_level.name",
        read_only=True,
    )
    fee_category_name = serializers.CharField(
        source="fee_category.name",
        read_only=True,
    )

    class Meta:
        model = FeeStructure
        fields = "__all__"


class FeeStructureWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeStructure
        exclude = ("school", "is_active")
        read_only_fields = ("id", "created_at", "updated_at")
