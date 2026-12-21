from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.academics.views import (
    AcademicSessionViewSet,
    ClassTeacherAssignmentCreateView,
    ClassTeacherAssignmentViewSet,
    ClassViewSet,
    TermViewSet,
)

app_name = "academics"

router = DefaultRouter()
router.register("sessions", AcademicSessionViewSet, basename="session")
router.register("terms", TermViewSet, basename="term")
router.register("classes", ClassViewSet, basename="class")
router.register(
    "teacher-assignments",
    ClassTeacherAssignmentViewSet,
    basename="teacher-assignment",
)

urlpatterns = [
    path(
        "teacher-assignments/assign/",
        ClassTeacherAssignmentCreateView.as_view(),
        name="teacher-assignment-create",
    ),
] + router.urls
