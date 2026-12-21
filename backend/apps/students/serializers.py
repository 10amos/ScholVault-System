from apps.core.serializers import ReadOnlyModelSerializer
from apps.students.models import Student, StudentEnrollment


class StudentSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = Student
        fields = "__all__"


class StudentEnrollmentSerializer(ReadOnlyModelSerializer):
    class Meta:
        model = StudentEnrollment
        fields = "__all__"
