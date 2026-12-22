from rest_framework.routers import DefaultRouter

from apps.payments.views import RefundViewSet

app_name = "refunds"

router = DefaultRouter()
router.register("", RefundViewSet, basename="refund")

urlpatterns = router.urls
