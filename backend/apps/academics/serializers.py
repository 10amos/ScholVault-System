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


class TermSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Term
        fields = "__all__"


class ClassSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Class
        fields = "__all__"


class ClassTeacherAssignmentSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = ClassTeacherAssignment
        fields = "__all__"


class ClassTeacherAssignmentCreateSerializer(serializers.Serializer):
    class_id = serializers.UUIDField()
    teacher_id = serializers.UUIDField()
