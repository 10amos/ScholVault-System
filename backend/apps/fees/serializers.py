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
    class Meta:
        model = FeeStructure
        fields = "__all__"


class FeeStructureWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeeStructure
        exclude = ("school", "is_active")
        read_only_fields = ("id", "created_at", "updated_at")
