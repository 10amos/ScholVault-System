from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.notifications.views import ContactInquiryView


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response({"status": "healthy", "service": "ScholVault API"})


api_v1_urlpatterns = [
    path("health/", health_check, name="health"),
    path("contact/", ContactInquiryView.as_view(), name="contact-inquiry"),
    path("auth/", include("apps.accounts.auth_urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("schools/", include("apps.schools.urls")),
    path("academics/", include("apps.academics.urls")),
    path("students/", include("apps.students.urls")),
    path("parents/", include("apps.parents.urls")),
    path("fees/", include("apps.fees.urls")),
    path("wallets/", include("apps.wallets.urls")),
    path("payments/", include("apps.payments.urls")),
    path("refunds/", include("apps.payments.refund_urls")),
    path("collections/", include("apps.collections.urls")),
    path("payment-plans/", include("apps.collections.plan_urls")),
    path(
        "payment-authorizations/",
        include("apps.collections.authorization_urls"),
    ),
    path(
        "collection-attempts/",
        include("apps.collections.attempt_urls"),
    ),
    path(
        "finance/reconciliation/",
        include("apps.payments.reconciliation_urls"),
    ),
    path("finance/", include("apps.payments.finance_urls")),
    path("invoices/", include("apps.invoices.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("audit/", include("apps.audit.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "api/v1/",
        include((api_v1_urlpatterns, "v1"), namespace="v1"),
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
