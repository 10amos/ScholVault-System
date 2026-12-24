from rest_framework import serializers

from apps.core.serializers import ReadOnlyModelSerializer
from apps.parents.models import ParentStudentRelationship
from apps.students.models import Student, StudentEnrollment


class StudentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        exclude = ("school",)
        read_only_fields = ("id", "status", "created_at", "updated_at")
        extra_kwargs = {"admission_number": {"required": False, "allow_blank": True}}


class StudentParentInputSerializer(serializers.Serializer):
    parent_id = serializers.UUIDField()
    relationship_type = serializers.ChoiceField(
        choices=ParentStudentRelationship.RelationshipType.choices,
    )
    is_primary_contact = serializers.BooleanField(default=False)
    can_receive_notifications = serializers.BooleanField(default=True)


class StudentCreateSerializer(StudentSerializer):
    academic_session_id = serializers.UUIDField(required=False, write_only=True)
    class_id = serializers.UUIDField(required=False, write_only=True)
    enrollment_date = serializers.DateField(required=False, write_only=True)
    parent_links = StudentParentInputSerializer(
        many=True,
        required=False,
        write_only=True,
    )


class EnrollmentInputSerializer(serializers.Serializer):
    academic_session_id = serializers.UUIDField()
    class_id = serializers.UUIDField()
    enrollment_date = serializers.DateField()


class TransferInputSerializer(serializers.Serializer):
    class_id = serializers.UUIDField()
    effective_date = serializers.DateField(required=False)


class LifecycleInputSerializer(serializers.Serializer):
    effective_date = serializers.DateField(required=False)


class StudentEnrollmentSerializer(ReadOnlyModelSerializer):
    academic_session_name = serializers.CharField(
        source="academic_session.name",
        read_only=True,
    )
    class_name = serializers.CharField(source="class_level.name", read_only=True)
    class_level_number = serializers.IntegerField(
        source="class_level.level",
        read_only=True,
    )

    class Meta:
        model = StudentEnrollment
        fields = [
            "id",
            "student",
            "school",
            "academic_session",
            "academic_session_name",
            "class_level",
            "class_name",
            "class_level_number",
            "enrollment_date",
            "withdrawal_date",
            "status",
            "created_at",
            "updated_at",
        ]


class StudentProfileSerializer(serializers.ModelSerializer):
    enrollment_history = serializers.SerializerMethodField()
    parents = serializers.SerializerMethodField()
    invoices = serializers.SerializerMethodField()
    outstanding_balance = serializers.SerializerMethodField()

    class Meta:
        model = Student
        exclude = ("school",)

    def get_enrollment_history(self, student):
        return StudentEnrollmentSerializer(
            student.enrollments.select_related(
                "academic_session",
                "class_level",
            ),
            many=True,
        ).data

    def get_parents(self, student):
        relationships = (
            ParentStudentRelationship.objects.filter(
                school=student.school,
                student=student,
            )
            .select_related("parent__user")
            .order_by("-is_primary_contact")
        )
        return [
            {
                "id": str(link.parent_id),
                "relationship_id": str(link.pk),
                "first_name": link.parent.user.first_name,
                "last_name": link.parent.user.last_name,
                "email": link.parent.user.email,
                "phone_number": link.parent.user.phone_number,
                "relationship_type": link.relationship_type,
                "is_primary_contact": link.is_primary_contact,
            }
            for link in relationships
        ]

    def get_invoices(self, student):
        invoices = student.invoices.exclude(status="CANCELLED").order_by("-issue_date")[
            :25
        ]
        return [
            {
                "id": str(invoice.pk),
                "invoice_number": invoice.invoice_number,
                "status": invoice.status,
                "total_amount": invoice.total_amount,
                "balance_due": invoice.balance_due,
                "due_date": invoice.due_date,
            }
            for invoice in invoices
        ]

    def get_outstanding_balance(self, student):
        from django.db.models import Sum

        return (
            student.invoices.exclude(status__in=["PAID", "CANCELLED"]).aggregate(
                total=Sum("balance_due")
            )["total"]
            or 0
        )
