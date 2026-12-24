import logging

from celery import shared_task

from apps.ledger.models import LedgerJournal
from apps.payments.gateway_services import verify_and_process_deposit
from apps.payments.gateways.paystack import PaymentProviderError
from apps.payments.models import PaymentIntent

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(PaymentProviderError,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def verify_pending_deposits(self):
    references = list(
        PaymentIntent.objects.filter(status=PaymentIntent.Status.PENDING)
        .order_by("created_at")
        .values_list("reference", flat=True)[:250]
    )
    for reference in references:
        verify_and_process_deposit(reference)
    return {"checked": len(references)}


@shared_task
def detect_uncredited_deposits():
    successful = list(
        PaymentIntent.objects.filter(
            status=PaymentIntent.Status.SUCCESSFUL
        ).values_list("provider", "reference")
    )
    posted_references = set(
        LedgerJournal.objects.filter(
            reference__in=[
                f"{provider}:{reference}" for provider, reference in successful
            ],
            status=LedgerJournal.Status.POSTED,
        ).values_list("reference", flat=True)
    )
    missing = [
        (provider, reference)
        for provider, reference in successful
        if f"{provider}:{reference}" not in posted_references
    ]
    for provider, reference in missing:
        logger.error(
            "Successful %s payment intent has no posted deposit journal: %s",
            provider,
            reference,
        )
    return {"uncredited_count": len(missing)}


@shared_task
def review_failed_payment_intents():
    failed_count = PaymentIntent.objects.filter(
        status__in=[PaymentIntent.Status.FAILED, PaymentIntent.Status.ABANDONED]
    ).count()
    logger.info("Daily failed/abandoned payment review found %s intents.", failed_count)
    return {"failed_or_abandoned_count": failed_count}
