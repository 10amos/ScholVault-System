from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.wallets.views import WalletTransactionDetailView, WalletViewSet

app_name = "wallets"

router = DefaultRouter()
router.register("", WalletViewSet, basename="wallet")

urlpatterns = [
    path(
        "transactions/<uuid:pk>/",
        WalletTransactionDetailView.as_view({"get": "retrieve"}),
        name="transaction-detail",
    ),
] + router.urls
