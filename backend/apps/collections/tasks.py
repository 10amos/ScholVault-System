import logging
import smtplib
from datetime import datetime, timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from apps.collections.debit_services import execute_scheduled_collection
from apps.collections.models import CollectionNotification
from apps.collections.scheduler_services import (
    generate_collection_summary as build_collection_summary,
    identify_due_instalments as find_due_instalments,
    identify_due_payment_plans as find_due_payment_plans,
    mark_overdue_invoices as update_overdue_invoices,
    notify_upcoming_collections as create_upcoming_notifications,
    recover_stale_collection_attempts,
    retry_failed_collections as retry_due_failures,
    update_payment_plan_status as refresh_payment_plans,
)

logger = logging.getLogger(__name__)


@shared_task(name="apps.collections.tasks.identify_due_payment_plans")
def identify_due_payment_plans():
    plan_ids = find_due_payment_plans()
    for plan_id in plan_ids:
        identify_due_instalments.delay(plan_id)
    logger.info("Queued due instalment scans for %d payment plans.", len(plan_ids))
    return len(plan_ids)


@shared_task(name="apps.collections.tasks.identify_due_instalments")
def identify_due_instalments(payment_plan_id=None):
    count = find_due_instalments(payment_plan_id=payment_plan_id)
    logger.info("Queued %d due collection attempts.", count)
    return count


@shared_task(name="apps.collections.tasks.execute_collection_attempt")
def execute_collection_attempt(
    payment_plan_id,
    instalment_id,
    idempotency_key,
    scheduled_for=None,
):
    parsed_schedule = (
        datetime.fromisoformat(scheduled_for)
        if scheduled_for
        else None
    )
    attempt = execute_scheduled_collection(
        payment_plan_id=payment_plan_id,
        instalment_id=instalment_id,
        idempotency_key=idempotency_key,
        scheduled_for=parsed_schedule,
    )
    logger.info(
        "Collection attempt %s completed with status %s.",
        attempt.attempt_reference,
        attempt.status,
    )
    return {
        "attempt_id": str(attempt.pk),
        "status": attempt.status,
        "failure_reason": attempt.failure_reason,
    }


@shared_task(name="apps.collections.tasks.retry_failed_collections")
def retry_failed_collections():
    count = retry_due_failures()
    logger.info("Queued %d eligible collection retries.", count)
    return count


@shared_task(name="apps.collections.tasks.mark_overdue_invoices")
def mark_overdue_invoices():
    count = update_overdue_invoices()
    logger.info("Marked %d invoices overdue.", count)
    return count


@shared_task(name="apps.collections.tasks.update_payment_plan_status")
def update_payment_plan_status():
    count = refresh_payment_plans()
    logger.info("Reconciled %d payment plan or instalment records.", count)
    return count


@shared_task(name="apps.collections.tasks.notify_upcoming_collections")
def notify_upcoming_collections():
    count = create_upcoming_notifications()
    logger.info("Created %d upcoming collection notifications.", count)
    return count


@shared_task(name="apps.collections.tasks.detect_stale_collection_attempts")
def detect_stale_collection_attempts():
    count = recover_stale_collection_attempts()
    logger.warning("Recovered %d stale collection attempts.", count)
    return count


@shared_task(name="apps.collections.tasks.generate_collection_summary")
def generate_collection_summary():
    summaries = build_collection_summary()
    logger.info("Generated collection summaries for %d schools.", len(summaries))
    return summaries


@shared_task(
    bind=True,
    name="apps.collections.tasks.deliver_collection_notification",
    max_retries=3,
)
def deliver_collection_notification(self, notification_id):
    now = timezone.now()
    with transaction.atomic():
        notification = CollectionNotification.objects.select_for_update(
            of=("self",)
        ).get(pk=notification_id)
        if notification.status == CollectionNotification.Status.SENT:
            return notification.status
        if (
            notification.status == CollectionNotification.Status.PROCESSING
            and notification.last_attempted_at
            and notification.last_attempted_at
            > now - timedelta(minutes=settings.COLLECTION_STALE_ATTEMPT_MINUTES)
        ):
            return notification.status
        if notification.attempt_count >= 4:
            notification.status = CollectionNotification.Status.FAILED
            notification.last_error = "Notification retry limit reached."
            notification.save(update_fields=["status", "last_error", "updated_at"])
            return notification.status
        notification.status = CollectionNotification.Status.PROCESSING
        notification.attempt_count += 1
        notification.last_attempted_at = now
        notification.last_error = ""
        notification.save(
            update_fields=[
                "status",
                "attempt_count",
                "last_attempted_at",
                "last_error",
                "updated_at",
            ]
        )

    try:
        sent = send_mail(
            notification.subject,
            notification.message,
            settings.DEFAULT_FROM_EMAIL,
            [notification.recipient_email],
            fail_silently=False,
        )
        if sent != 1:
            raise smtplib.SMTPException("The email backend did not accept the message.")
    except (OSError, smtplib.SMTPException) as exc:
        with transaction.atomic():
            notification = CollectionNotification.objects.select_for_update(
                of=("self",)
            ).get(pk=notification_id)
            notification.status = CollectionNotification.Status.FAILED
            notification.last_error = str(exc)[:500]
            notification.save(
                update_fields=["status", "last_error", "updated_at"]
            )
        raise self.retry(
            exc=exc,
            countdown=min(300, 30 * notification.attempt_count),
        )

    with transaction.atomic():
        notification = CollectionNotification.objects.select_for_update(
            of=("self",)
        ).get(pk=notification_id)
        notification.status = CollectionNotification.Status.SENT
        notification.delivered_at = timezone.now()
        notification.save(update_fields=["status", "delivered_at", "updated_at"])
    return CollectionNotification.Status.SENT
