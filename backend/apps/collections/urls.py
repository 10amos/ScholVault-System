from rest_framework.routers import DefaultRouter

from apps.collections.views import FeeCollectionPolicyViewSet

app_name = "collections"

router = DefaultRouter()
router.register("", FeeCollectionPolicyViewSet, basename="collection-policy")

urlpatterns = router.urls
