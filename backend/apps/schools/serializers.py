from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.schools.models import School, SchoolSettings


class SchoolSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = School
        fields = "__all__"


class PlatformSchoolSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = School
        fields = (
            "id",
            "name",
            "school_code",
            "city",
            "state",
            "country",
            "status",
            "created_at",
        )


class PlatformSchoolCreateSerializer(serializers.ModelSerializer):
    school_code = serializers.RegexField(
        regex=r"^[A-Za-z0-9][A-Za-z0-9_-]*$",
        max_length=32,
    )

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
        extra_kwargs = {
            "email": {"required": False, "allow_blank": True},
            "phone_number": {"required": False, "allow_blank": True},
            "address": {"required": False, "allow_blank": True},
            "city": {"required": False, "allow_blank": True},
            "state": {"required": False, "allow_blank": True},
            "country": {"required": False},
        }

    def validate_school_code(self, value):
        school_code = value.strip().upper()
        if School.objects.filter(school_code__iexact=school_code).exists():
            raise serializers.ValidationError(
                "A school with this school code already exists."
            )
        return school_code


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
