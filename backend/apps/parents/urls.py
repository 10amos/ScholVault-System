from rest_framework.routers import DefaultRouter

from apps.parents.views import ParentStudentRelationshipViewSet, ParentViewSet

app_name = "parents"

router = DefaultRouter()
router.register(
    "relationships",
    ParentStudentRelationshipViewSet,
    basename="relationship",
)
router.register("", ParentViewSet, basename="parent")

urlpatterns = router.urls
