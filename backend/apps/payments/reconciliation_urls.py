from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.payments.reconciliation_views import (
    ReconciliationItemResolveView,
    ReconciliationViewSet,
)

app_name = "reconciliation"

router = DefaultRouter()
router.register("", ReconciliationViewSet, basename="reconciliation")

urlpatterns = [
    *router.urls,
    path(
        "items/<uuid:item_id>/resolve/",
        ReconciliationItemResolveView.as_view(),
        name="resolve-item",
    ),
]
