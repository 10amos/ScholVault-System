from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsPlatformSuperAdmin
from apps.payments.models import PaymentIntent, PaymentWebhookEvent


class PlatformWebhookPagination(LimitOffsetPagination):
    default_limit = 25
    max_limit = 100


def _provider_configuration(provider_code):
    if provider_code == PaymentIntent.Provider.PAYSTACK:
        secret_key = settings.PAYSTACK_SECRET_KEY.strip()
        test_key_prefix = "sk_test_"
        live_key_prefix = "sk_live_"
    else:
        secret_key = settings.FLUTTERWAVE_SECRET_KEY.strip()
        test_key_prefix = "FLWSECK_TEST-"
        live_key_prefix = "FLWSECK-"
    if settings.PAYMENT_PROVIDER != provider_code:
        state = "NOT_SELECTED"
    elif not secret_key or secret_key.startswith("replace-with-"):
        state = "NOT_CONFIGURED"
    elif secret_key.startswith(test_key_prefix):
        state = "SANDBOX_CONFIGURED"
    elif secret_key.startswith(live_key_prefix):
        state = "LIVE_KEY_BLOCKED"
    else:
        state = "KEY_FORMAT_REVIEW"
    return {
        "state": state,
        "live_processing_enabled": settings.PAYMENT_LIVE_PROCESSING_ENABLED,
    }


def _provider_rows():
    return [
        {
            "key": "PAYSTACK",
            "name": "Paystack Checkout",
            "implemented": True,
            "environment": "Sandbox only",
            **_provider_configuration(PaymentIntent.Provider.PAYSTACK),
            "capability": "Parent wallet deposits",
        },
        {
            "key": "FLUTTERWAVE",
            "name": "Flutterwave Checkout",
            "implemented": True,
            "environment": "Sandbox only",
            **_provider_configuration(PaymentIntent.Provider.FLUTTERWAVE),
            "capability": "Parent wallet deposits",
        },
        {
            "key": "PROVIDUS",
            "name": "Providus Virtual Accounts",
            "implemented": False,
            "environment": "Not integrated",
            "state": "UNAVAILABLE",
            "live_processing_enabled": False,
            "capability": "Virtual accounts are not implemented",
        },
        {
            "key": "NIBSS",
            "name": "NIBSS Instant Settlement",
            "implemented": False,
            "environment": "Not integrated",
            "state": "UNAVAILABLE",
            "live_processing_enabled": False,
            "capability": "Settlement processing is not implemented",
        },
    ]


class PlatformPaymentOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsPlatformSuperAdmin]

    def get(self, request):
        now = timezone.now()
        since = now - timedelta(hours=24)
        verified_deposits = PaymentIntent.objects.filter(
            status=PaymentIntent.Status.SUCCESSFUL,
            verified_at__gte=since,
        )
        deposit_totals = verified_deposits.aggregate(
            count=Count("id"),
            amount=Sum("amount"),
        )

        recent_events = PaymentWebhookEvent.objects.filter(received_at__gte=since)
        event_totals = recent_events.aggregate(
            total=Count("id"),
            processed=Count(
                "id",
                filter=Q(status=PaymentWebhookEvent.Status.PROCESSED),
            ),
            rejected=Count(
                "id",
                filter=Q(status=PaymentWebhookEvent.Status.REJECTED),
            ),
        )
        total_events = event_totals["total"]
        processed_events = event_totals["processed"]
        processing_rate = (
            round(processed_events * 100 / total_events, 2) if total_events else None
        )

        events = PaymentWebhookEvent.objects.all()
        search = request.query_params.get("search", "").strip()[:100]
        status_filter = request.query_params.get("status", "").strip().upper()
        valid_statuses = PaymentWebhookEvent.Status.values
        if status_filter and status_filter not in valid_statuses:
            raise ValidationError({"status": "Select a valid webhook event status."})
        if search:
            matching_school_references = PaymentIntent.objects.filter(
                school__name__icontains=search
            ).values_list("reference", flat=True)
            events = events.filter(
                Q(event_key__icontains=search)
                | Q(provider__icontains=search)
                | Q(event_type__icontains=search)
                | Q(reference__icontains=search)
                | Q(reference__in=matching_school_references)
            )
        if status_filter:
            events = events.filter(status=status_filter)

        paginator = PlatformWebhookPagination()
        page = paginator.paginate_queryset(
            events.order_by("-received_at", "event_key"),
            request,
            view=self,
        )
        references = {event.reference for event in page if event.reference}
        school_by_reference = dict(
            PaymentIntent.objects.filter(reference__in=references).values_list(
                "reference",
                "school__name",
            )
        )
        serialized_events = [
            {
                "event_key": event.event_key,
                "provider": event.provider,
                "event_type": event.event_type,
                "reference": event.reference,
                "school_name": school_by_reference.get(event.reference),
                "signature_valid": event.signature_valid,
                "status": event.status,
                "received_at": event.received_at,
                "processed_at": event.processed_at,
                "processing_time_ms": (
                    round(
                        (event.processed_at - event.received_at).total_seconds() * 1000
                    )
                    if event.processed_at
                    else None
                ),
            }
            for event in page
        ]

        return Response(
            {
                "summary": {
                    "supported_rails": sum(
                        row["implemented"] for row in _provider_rows()
                    ),
                    "configured_rails": sum(
                        row["state"] == "SANDBOX_CONFIGURED"
                        for row in _provider_rows()
                        if row["implemented"]
                    ),
                    "verified_deposits_24h_count": deposit_totals["count"],
                    "verified_deposits_24h_amount": format(
                        deposit_totals["amount"] or Decimal("0.00"),
                        "f",
                    ),
                    "webhook_events_24h_count": total_events,
                    "processed_webhooks_24h_count": processed_events,
                    "rejected_webhooks_24h_count": event_totals["rejected"],
                    "webhook_processing_rate_24h": processing_rate,
                    "provider_api_latency_ms": None,
                },
                "providers": _provider_rows(),
                "events": serialized_events,
                "pagination": {
                    "count": paginator.count,
                    "next": paginator.get_next_link(),
                    "previous": paginator.get_previous_link(),
                },
            }
        )
