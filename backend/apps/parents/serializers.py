from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.parents.models import Parent, ParentStudentRelationship


class ParentSerializer(ReadOnlyModelSerializer):
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    email_verified = serializers.BooleanField(
        source="user.email_verified",
        read_only=True,
    )

    class Meta:
        model = Parent
        fields = "__all__"


class ParentWriteSerializer(serializers.Serializer):
    user_id = serializers.UUIDField(required=False)
    occupation = serializers.CharField(max_length=150, required=False, allow_blank=True)
    residential_address = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
    )
    emergency_contact = serializers.CharField(
        max_length=30,
        required=False,
        allow_blank=True,
    )
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)
    phone_number = serializers.CharField(
        max_length=30, required=False, allow_blank=True
    )


class ParentDetailSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)
    email_verified = serializers.BooleanField(
        source="user.email_verified", read_only=True
    )
    account_active = serializers.BooleanField(source="user.is_active", read_only=True)
    students = serializers.SerializerMethodField()

    class Meta:
        model = Parent
        exclude = ("school",)

    def get_students(self, parent):
        relationships = parent.student_relationships.select_related("student").order_by(
            "student__last_name", "student__first_name"
        )
        return [
            {
                "id": str(link.student_id),
                "name": f"{link.student.first_name} {link.student.last_name}",
                "admission_number": link.student.admission_number,
                "relationship_type": link.relationship_type,
                "is_primary_contact": link.is_primary_contact,
            }
            for link in relationships
        ]


class ParentStudentLinkSerializer(serializers.Serializer):
    student_id = serializers.UUIDField()
    relationship_type = serializers.ChoiceField(
        choices=ParentStudentRelationship.RelationshipType.choices,
    )
    is_primary_contact = serializers.BooleanField(default=False)
    can_receive_notifications = serializers.BooleanField(default=True)


class ParentInvitationRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    student_id = serializers.UUIDField()
    relationship_type = serializers.ChoiceField(
        choices=ParentStudentRelationship.RelationshipType.choices,
    )


class ParentInvitationResendSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ParentStudentRelationshipSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = ParentStudentRelationship
        fields = "__all__"
