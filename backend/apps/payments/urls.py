from rest_framework.routers import DefaultRouter

from apps.payments.views import InvoicePaymentAllocationViewSet

app_name = "payments"

router = DefaultRouter()
router.register(
    "allocations",
    InvoicePaymentAllocationViewSet,
    basename="invoice-payment-allocation",
)

urlpatterns = router.urls
