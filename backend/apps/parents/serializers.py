from apps.core.serializers import ReadOnlyModelSerializer
from apps.parents.models import Parent, ParentStudentRelationship


class ParentSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Parent
        fields = "__all__"


class ParentStudentRelationshipSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = ParentStudentRelationship
        fields = "__all__"
