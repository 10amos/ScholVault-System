from rest_framework.routers import DefaultRouter

from apps.collections.views import PaymentAuthorizationViewSet

app_name = "payment-authorizations"

router = DefaultRouter()
router.register("", PaymentAuthorizationViewSet, basename="payment-authorization")

urlpatterns = router.urls
