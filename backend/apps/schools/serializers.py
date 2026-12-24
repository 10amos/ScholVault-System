import re

from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.schools.models import School, SchoolSettings


class PlatformSchoolOnboardSerializer(serializers.ModelSerializer):
    class Meta:
        model = School
        fields = (
            "name",
            "school_code",
            "email",
            "phone_number",
            "address",
            "city",
            "state",
            "country",
        )

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("School name cannot be blank.")
        return value

    def validate_school_code(self, value):
        value = value.strip().upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]*", value):
            raise serializers.ValidationError(
                "Use letters, numbers, hyphens, and underscores; "
                "start with a letter or number."
            )
        return value


class SchoolSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = School
        fields = "__all__"


class SchoolProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = School
        fields = (
            "id",
            "name",
            "school_code",
            "email",
            "phone_number",
            "address",
            "city",
            "state",
            "country",
            "logo",
            "status",
        )
        read_only_fields = ("id", "school_code", "status")


class SchoolSettingsSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = SchoolSettings
        fields = "__all__"


class WritableSchoolSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SchoolSettings
        exclude = ("school",)
        read_only_fields = ("id", "created_at", "updated_at")
