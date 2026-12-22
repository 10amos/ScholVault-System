from rest_framework.routers import DefaultRouter

from apps.collections.views import ParentPaymentPlanViewSet

app_name = "payment-plans"

router = DefaultRouter()
router.register("", ParentPaymentPlanViewSet, basename="payment-plan")

urlpatterns = router.urls
