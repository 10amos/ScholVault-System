from rest_framework.routers import DefaultRouter

from apps.students.views import StudentEnrollmentViewSet, StudentViewSet

app_name = "students"

router = DefaultRouter()
router.register("", StudentViewSet, basename="student")
router.register("enrollments", StudentEnrollmentViewSet, basename="enrollment")

urlpatterns = router.urls
