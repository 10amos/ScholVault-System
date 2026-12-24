from rest_framework import serializers

from apps.academics.models import (
    AcademicSession,
    Class,
    ClassTeacherAssignment,
    Term,
)
from apps.core.serializers import ReadOnlyModelSerializer


class AcademicSessionSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = AcademicSession
        fields = "__all__"


class AcademicSessionWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicSession
        exclude = ("school",)
        read_only_fields = ("id", "is_current", "created_at", "updated_at")


class TermSerializer(ReadOnlyModelSerializer):
    academic_session_name = serializers.CharField(
        source="academic_session.name",
        read_only=True,
    )

    class Meta:
        model = Term
        fields = "__all__"


class TermWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Term
        exclude = ("school",)
        read_only_fields = ("id", "created_at", "updated_at")


class ClassSerializer(ReadOnlyModelSerializer):
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Class
        fields = "__all__"

    def get_student_count(self, school_class):
        if hasattr(school_class, "active_student_count"):
            return school_class.active_student_count
        return school_class.enrollments.filter(status="ENROLLED").count()


class ClassWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Class
        exclude = ("school",)
        read_only_fields = ("id", "created_at", "updated_at")


class ClassTeacherAssignmentSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = ClassTeacherAssignment
        fields = "__all__"


class ClassTeacherAssignmentCreateSerializer(serializers.Serializer):
    class_id = serializers.UUIDField()
    teacher_id = serializers.UUIDField()
