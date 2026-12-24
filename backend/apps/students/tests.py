from datetime import date

from django.test import TestCase

from apps.academics.models import AcademicSession, Class
from apps.schools.services import create_school
from apps.students.models import Student, StudentEnrollment
from apps.students.serializers import StudentProfileSerializer


class StudentProfileSerializerTests(TestCase):
    def test_enrollment_history_includes_human_readable_session_and_class(self):
        school = create_school(name="Profile School", school_code="PROFILE")
        session = AcademicSession.objects.create(
            school=school,
            name="2026/2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 6, 30),
        )
        class_level = Class.objects.create(
            school=school,
            name="Year 1",
            level=1,
        )
        student = Student.objects.create(
            school=school,
            admission_number="PROFILE-001",
            first_name="Sam",
            last_name="Student",
            date_of_birth=date(2018, 5, 10),
        )
        StudentEnrollment.objects.create(
            school=school,
            student=student,
            academic_session=session,
            class_level=class_level,
            enrollment_date=date(2026, 9, 1),
        )

        profile = StudentProfileSerializer(student).data
        enrollment = profile["enrollment_history"][0]

        self.assertEqual(enrollment["academic_session_name"], "2026/2027")
        self.assertEqual(enrollment["class_name"], "Year 1")
        self.assertEqual(enrollment["class_level_number"], 1)
