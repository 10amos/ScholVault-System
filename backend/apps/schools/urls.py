from rest_framework.routers import DefaultRouter

from apps.schools.views import SchoolSettingsViewSet, SchoolViewSet

app_name = "schools"

router = DefaultRouter()
router.register("settings", SchoolSettingsViewSet, basename="school-settings")
router.register("", SchoolViewSet, basename="school")

urlpatterns = router.urls
