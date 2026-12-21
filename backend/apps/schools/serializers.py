from apps.core.serializers import ReadOnlyModelSerializer
from apps.schools.models import School, SchoolSettings


class SchoolSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = School
        fields = "__all__"


class SchoolSettingsSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = SchoolSettings
        fields = "__all__"
