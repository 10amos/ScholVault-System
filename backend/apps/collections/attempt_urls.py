from rest_framework.routers import DefaultRouter

from apps.collections.views import CollectionAttemptViewSet

app_name = "collection-attempts"

router = DefaultRouter()
router.register("", CollectionAttemptViewSet, basename="collection-attempt")

urlpatterns = router.urls
