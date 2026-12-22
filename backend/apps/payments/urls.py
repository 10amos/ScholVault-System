from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.payments.platform_views import PlatformPaymentOverviewView
from apps.payments.views import (
    InvoicePaymentAllocationViewSet,
    PaymentInitializeView,
    PaymentStatusView,
    PaymentWebhookView,
)

app_name = "payments"

router = DefaultRouter()
router.register(
    "allocations",
    InvoicePaymentAllocationViewSet,
    basename="invoice-payment-allocation",
)

urlpatterns = [
    *router.urls,
    path(
        "platform-overview/",
        PlatformPaymentOverviewView.as_view(),
        name="platform-payment-overview",
    ),
    path("initialize/", PaymentInitializeView.as_view(), name="initialize"),
    path(
        "<str:reference>/status/",
        PaymentStatusView.as_view(),
        name="status",
    ),
    path(
        "webhooks/<str:provider>/",
        PaymentWebhookView.as_view(),
        name="webhook",
    ),
]
