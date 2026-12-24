from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.schools.views import (
    PlatformSchoolOnboardView,
    SchoolDashboardView,
    SchoolProfileView,
    SchoolSettingsView,
    SchoolSettingsViewSet,
    SchoolViewSet,
)

app_name = "schools"

router = DefaultRouter()
router.register("settings", SchoolSettingsViewSet, basename="school-settings")
router.register("", SchoolViewSet, basename="school")

urlpatterns = [
    path("dashboard/", SchoolDashboardView.as_view(), name="dashboard"),
    path(
        "onboard/", PlatformSchoolOnboardView.as_view(), name="platform-school-onboard"
    ),
    path("profile/", SchoolProfileView.as_view(), name="profile"),
    path("settings/", SchoolSettingsView.as_view(), name="settings"),
] + router.urls
