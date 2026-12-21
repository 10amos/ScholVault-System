from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.students.views import StudentEnrollmentViewSet, StudentViewSet

app_name = "students"

router = DefaultRouter()
router.register("enrollments", StudentEnrollmentViewSet, basename="enrollment")

urlpatterns = [
    path("", StudentViewSet.as_view({"get": "list"}), name="student-list"),
    path(
        "<uuid:pk>/",
        StudentViewSet.as_view({"get": "retrieve"}),
        name="student-detail",
    ),
] + router.urls
