from rest_framework.routers import DefaultRouter

from apps.fees.views import FeeCategoryViewSet, FeeStructureViewSet

app_name = "fees"

router = DefaultRouter()
router.register("categories", FeeCategoryViewSet, basename="category")
router.register("structures", FeeStructureViewSet, basename="structure")

urlpatterns = router.urls
