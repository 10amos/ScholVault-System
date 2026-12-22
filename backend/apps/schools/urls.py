from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.schools.views import (
    PlatformDashboardView,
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
        "platform-overview/",
        PlatformDashboardView.as_view(),
        name="platform-dashboard",
    ),
    path("profile/", SchoolProfileView.as_view(), name="profile"),
    path("settings/", SchoolSettingsView.as_view(), name="settings"),
] + router.urls
