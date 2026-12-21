from rest_framework.routers import DefaultRouter

from apps.invoices.views import InvoiceItemViewSet, InvoiceViewSet

app_name = "invoices"

router = DefaultRouter()
router.register("items", InvoiceItemViewSet, basename="item")
router.register("", InvoiceViewSet, basename="invoice")

urlpatterns = router.urls
