import logging
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.collections.models import (
    CollectionAttempt,
    CollectionNotification,
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)
from apps.invoices.models import Invoice
from apps.schools.models import School, SchoolSettings

logger = logging.getLogger(__name__)
ZERO = Decimal("0.00")
ACTIVE_PLAN_STATUSES = [
    ParentPaymentPlan.Status.PENDING,
    ParentPaymentPlan.Status.ACTIVE,
    ParentPaymentPlan.Status.PAUSED,
]
RETRYABLE_FAILURES = {
    CollectionAttempt.FailureReason.INSUFFICIENT_FUNDS,
    CollectionAttempt.FailureReason.SYSTEM_ERROR,
}


def school_timezone(school_id):
    timezone_name = (
        SchoolSettings.objects.filter(school_id=school_id)
        .values_list("timezone", flat=True)
        .first()
        or "Africa/Lagos"
    )
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        logger.exception(
            "Invalid timezone %s configured for school %s",
            timezone_name,
            school_id,
        )
        raise ValidationError("The school's configured timezone is invalid.") from exc


def school_local_date(school_id, moment=None):
    return timezone.localdate(moment, timezone=school_timezone(school_id))


def _active_authorization(plan, local_today):
    return PaymentAuthorization.objects.filter(
        school_id=plan.school_id,
        parent_id=plan.parent_id,
        payment_plan=plan,
        wallet__school_id=plan.school_id,
        wallet__parent_id=plan.parent_id,
        wallet__status="ACTIVE",
        authorization_status=PaymentAuthorization.Status.AUTHORIZED,
        withdrawn_at__isnull=True,
        expiry_date__gte=local_today,
    ).exists()


def identify_due_payment_plans():
    due_plan_ids = []
    plans = ParentPaymentPlan.objects.filter(
        status=ParentPaymentPlan.Status.ACTIVE,
        collection_policy__status=FeeCollectionPolicy.Status.ACTIVE,
        next_collection_date__isnull=False,
    ).only("id", "school_id", "next_collection_date")
    for plan in plans.iterator():
        if plan.next_collection_date <= school_local_date(plan.school_id):
            due_plan_ids.append(str(plan.pk))
    return due_plan_ids


def identify_due_instalments(payment_plan_id=None):
    plans = ParentPaymentPlan.objects.filter(
        status=ParentPaymentPlan.Status.ACTIVE,
        collection_policy__status=FeeCollectionPolicy.Status.ACTIVE,
    ).select_related("school", "collection_policy")
    if payment_plan_id:
        plans = plans.filter(pk=payment_plan_id)

    dispatched = 0
    from apps.collections.tasks import execute_collection_attempt

    for plan in plans.iterator():
        local_today = school_local_date(plan.school_id)
        if plan.next_collection_date and plan.next_collection_date > local_today:
            continue
        if not _active_authorization(plan, local_today):
            continue
        due_instalments = plan.instalments.filter(
            due_date__lte=local_today,
            status__in=[
                PaymentInstalment.Status.PENDING,
                PaymentInstalment.Status.OVERDUE,
            ],
        )
        for instalment in due_instalments.iterator():
            latest = instalment.collection_attempts.order_by("-attempt_number").first()
            if latest is None:
                next_attempt_number = 1
            elif (
                latest.status == CollectionAttempt.Status.SUCCESSFUL
                and instalment.status == PaymentInstalment.Status.PARTIALLY_PAID
            ):
                next_attempt_number = latest.attempt_number + 1
            else:
                continue
            if next_attempt_number > plan.collection_policy.maximum_retry_attempts + 1:
                if latest is not None:
                    _default_exhausted_plan(latest)
                continue
            execute_collection_attempt.delay(
                str(plan.pk),
                str(instalment.pk),
                _attempt_key(instalment.pk, next_attempt_number),
            )
            dispatched += 1
    return dispatched


def _attempt_key(instalment_id, attempt_number):
    return f"collection:{instalment_id}:{attempt_number}"


def retry_failed_collections(moment=None):
    moment = moment or timezone.now()
    retry_count = 0
    from apps.collections.tasks import execute_collection_attempt

    attempts = (
        CollectionAttempt.objects.filter(
            status=CollectionAttempt.Status.FAILED,
            failure_reason__in=RETRYABLE_FAILURES,
            payment_plan__status=ParentPaymentPlan.Status.ACTIVE,
            payment_plan__collection_policy__status=FeeCollectionPolicy.Status.ACTIVE,
        )
        .select_related("school", "payment_plan__collection_policy", "instalment")
        .order_by("created_at")
    )
    for attempt in attempts.iterator():
        latest = (
            CollectionAttempt.objects.filter(instalment_id=attempt.instalment_id)
            .order_by("-attempt_number")
            .first()
        )
        if latest is None or latest.pk != attempt.pk:
            continue
        local_today = school_local_date(attempt.school_id, moment)
        if not _active_authorization(attempt.payment_plan, local_today):
            continue
        policy = attempt.payment_plan.collection_policy
        if attempt.attempt_number >= policy.maximum_retry_attempts + 1:
            _default_exhausted_plan(attempt)
            continue
        last_attempt = attempt.attempted_at or attempt.completed_at
        if last_attempt is None:
            continue
        local_timezone = school_timezone(attempt.school_id)
        local_retry_date = (
            last_attempt.astimezone(local_timezone).date()
            + timedelta(days=policy.retry_interval_days)
        )
        if local_today < local_retry_date:
            continue
        next_number = attempt.attempt_number + 1
        scheduled_for = datetime.combine(
            local_retry_date,
            time.min,
            tzinfo=local_timezone,
        )
        execute_collection_attempt.delay(
            str(attempt.payment_plan_id),
            str(attempt.instalment_id),
            _attempt_key(attempt.instalment_id, next_number),
            scheduled_for.isoformat(),
        )
        retry_count += 1
    return retry_count


@transaction.atomic
def _default_exhausted_plan(attempt):
    plan = ParentPaymentPlan.objects.select_for_update(of=("self",)).get(
        pk=attempt.payment_plan_id,
        school_id=attempt.school_id,
    )
    instalment = PaymentInstalment.objects.select_for_update(of=("self",)).get(
        pk=attempt.instalment_id,
        payment_plan=plan,
    )
    latest = (
        CollectionAttempt.objects.filter(instalment=instalment)
        .order_by("-attempt_number")
        .first()
    )
    if (
        latest is None
        or latest.pk != attempt.pk
        or latest.status
        not in {
            CollectionAttempt.Status.FAILED,
            CollectionAttempt.Status.SUCCESSFUL,
        }
        or latest.attempt_number
        < plan.collection_policy.maximum_retry_attempts + 1
    ):
        return False
    if plan.status != ParentPaymentPlan.Status.ACTIVE:
        return False
    instalment.status = PaymentInstalment.Status.FAILED
    instalment.save(update_fields=["status", "updated_at"])
    plan.status = ParentPaymentPlan.Status.DEFAULTED
    plan.save(update_fields=["status", "updated_at"])
    return True


def mark_overdue_invoices():
    changed = 0
    candidates = Invoice.objects.filter(
        status__in=[Invoice.Status.ISSUED, Invoice.Status.PARTIALLY_PAID],
    ).select_related("school")
    for invoice in candidates.iterator():
        grace_period = (
            SchoolSettings.objects.filter(school_id=invoice.school_id)
            .values_list("payment_grace_period", flat=True)
            .first()
            or 0
        )
        if invoice.due_date + timedelta(days=grace_period) >= school_local_date(
            invoice.school_id
        ):
            continue
        with transaction.atomic():
            locked_invoice = Invoice.objects.select_for_update(of=("self",)).get(
                pk=invoice.pk,
                status__in=[Invoice.Status.ISSUED, Invoice.Status.PARTIALLY_PAID],
            )
            previous_status = locked_invoice.status
            locked_invoice.status = Invoice.Status.OVERDUE
            locked_invoice.save(update_fields=["status", "updated_at"])
            record_audit_log(
                school=locked_invoice.school,
                user=None,
                action=AuditLog.Action.UPDATE,
                instance=locked_invoice,
                previous_values={"status": previous_status},
                new_values={"status": locked_invoice.status},
            )
            changed += 1
    return changed


def update_payment_plan_status():
    updated = 0
    plans = ParentPaymentPlan.objects.filter(status__in=ACTIVE_PLAN_STATUSES)
    for plan_id in plans.values_list("pk", flat=True).iterator():
        with transaction.atomic():
            plan = (
                ParentPaymentPlan.objects.select_for_update(of=("self",))
                .select_related("school")
                .get(pk=plan_id)
            )
            paid = (
                plan.payment_allocations.aggregate(total=Sum("amount"))["total"]
                or ZERO
            )
            if paid > plan.total_amount:
                raise ValidationError(
                    f"Payment allocations exceed payment plan {plan.pk}."
                )
            for instalment in plan.instalments.select_for_update(of=("self",)):
                allocated = (
                    instalment.payment_allocations.aggregate(total=Sum("amount"))[
                        "total"
                    ]
                    or ZERO
                )
                if allocated > instalment.amount_due:
                    raise ValidationError(
                        f"Payment allocations exceed instalment {instalment.pk}."
                    )
                old_paid = instalment.amount_paid
                old_status = instalment.status
                instalment.amount_paid = allocated
                if allocated == instalment.amount_due:
                    instalment.status = PaymentInstalment.Status.PAID
                    instalment.paid_at = instalment.paid_at or timezone.now()
                elif allocated:
                    instalment.status = PaymentInstalment.Status.PARTIALLY_PAID
                elif instalment.due_date < school_local_date(plan.school_id):
                    instalment.status = PaymentInstalment.Status.OVERDUE
                elif old_status in {
                    PaymentInstalment.Status.OVERDUE,
                    PaymentInstalment.Status.FAILED,
                }:
                    instalment.status = PaymentInstalment.Status.PENDING
                if (
                    allocated != old_paid
                    or old_status != instalment.status
                ):
                    instalment.save(
                        update_fields=[
                            "amount_paid",
                            "status",
                            "paid_at",
                            "updated_at",
                        ]
                    )
                    updated += 1

            old_plan_values = (
                plan.amount_paid,
                plan.outstanding_amount,
                plan.next_collection_date,
                plan.status,
            )
            plan.amount_paid = paid
            plan.outstanding_amount = plan.total_amount - paid
            plan.next_collection_date = (
                plan.instalments.exclude(
                    status__in=[
                        PaymentInstalment.Status.PAID,
                        PaymentInstalment.Status.CANCELLED,
                    ]
                )
                .order_by("due_date")
                .values_list("due_date", flat=True)
                .first()
            )
            if plan.outstanding_amount == ZERO:
                plan.status = ParentPaymentPlan.Status.COMPLETED
            if old_plan_values != (
                plan.amount_paid,
                plan.outstanding_amount,
                plan.next_collection_date,
                plan.status,
            ):
                plan.save(
                    update_fields=[
                        "amount_paid",
                        "outstanding_amount",
                        "next_collection_date",
                        "status",
                        "updated_at",
                    ]
                )
                updated += 1
    return updated


def notify_upcoming_collections(moment=None):
    moment = moment or timezone.now()
    notifications_created = 0
    from apps.collections.tasks import deliver_collection_notification

    window_end = settings.COLLECTION_REMINDER_DAYS
    plans = ParentPaymentPlan.objects.filter(
        status=ParentPaymentPlan.Status.ACTIVE,
        collection_policy__status=FeeCollectionPolicy.Status.ACTIVE,
    ).select_related("school", "parent__user", "collection_policy", "invoice")
    for plan in plans.iterator():
        today = school_local_date(plan.school_id, moment)
        if not _active_authorization(plan, today):
            continue
        last_reminder_date = today + timedelta(days=window_end)
        instalments = plan.instalments.filter(
            status=PaymentInstalment.Status.PENDING,
            due_date__gt=today,
            due_date__lte=last_reminder_date,
        )
        for instalment in instalments.iterator():
            if not plan.parent.user.email:
                logger.warning(
                    "Skipping collection reminder without parent email: plan=%s",
                    plan.pk,
                )
                continue
            dedupe_key = f"upcoming:{instalment.pk}:{instalment.due_date.isoformat()}"
            notification, created = CollectionNotification.objects.get_or_create(
                school_id=plan.school_id,
                deduplication_key=dedupe_key,
                defaults={
                    "parent_id": plan.parent_id,
                    "payment_plan_id": plan.pk,
                    "instalment_id": instalment.pk,
                    "notification_type": (
                        CollectionNotification.Type.UPCOMING_COLLECTION
                    ),
                    "recipient_email": plan.parent.user.email,
                    "subject": f"Upcoming school-fee collection — {plan.school.name}",
                    "message": (
                        f"An automatic wallet collection of {plan.currency} "
                        f"{instalment.amount_due - instalment.amount_paid} is "
                        f"scheduled for {instalment.due_date.isoformat()} for "
                        f"invoice {plan.invoice.invoice_number}. You can review "
                        "or withdraw authorization in your parent portal."
                    ),
                },
            )
            if created:
                notifications_created += 1
            if (
                notification.status in {
                    CollectionNotification.Status.QUEUED,
                    CollectionNotification.Status.FAILED,
                }
                and notification.attempt_count < 4
            ):
                deliver_collection_notification.delay(str(notification.pk))
    return notifications_created


def recover_stale_collection_attempts(moment=None):
    moment = moment or timezone.now()
    cutoff = moment - timedelta(minutes=settings.COLLECTION_STALE_ATTEMPT_MINUTES)
    queryset = CollectionAttempt.objects.filter(
        status=CollectionAttempt.Status.PROCESSING,
        attempted_at__lt=cutoff,
    )
    if connection.features.has_select_for_update_skip_locked:
        queryset = queryset.select_for_update(skip_locked=True, of=("self",))

    recovered = 0
    from apps.collections.tasks import deliver_collection_notification

    with transaction.atomic():
        for attempt in queryset.iterator():
            if attempt.wallet_payment_id:
                attempt.status = CollectionAttempt.Status.SUCCESSFUL
                attempt.completed_at = attempt.completed_at or moment
                attempt.failure_reason = ""
            else:
                attempt.status = CollectionAttempt.Status.FAILED
                attempt.failure_reason = CollectionAttempt.FailureReason.SYSTEM_ERROR
                attempt.completed_at = moment
            attempt.save(
                update_fields=[
                    "status",
                    "failure_reason",
                    "completed_at",
                    "updated_at",
                ]
            )
            recovered += 1

        stale_notifications = CollectionNotification.objects.filter(
            status=CollectionNotification.Status.PROCESSING,
            last_attempted_at__lt=cutoff,
            attempt_count__lt=4,
        )
        for notification in stale_notifications:
            notification.status = CollectionNotification.Status.QUEUED
            notification.last_error = "Delivery worker stopped before recording a result."
            notification.save(update_fields=["status", "last_error", "updated_at"])
            transaction.on_commit(
                lambda notification_id=str(notification.pk): (
                    deliver_collection_notification.delay(notification_id)
                ),
                robust=True,
            )
    return recovered


def generate_collection_summary(moment=None):
    moment = moment or timezone.now()
    summaries = []
    for school in School.objects.filter(status=School.Status.ACTIVE).iterator():
        local_today = school_local_date(school.pk, moment)
        local_timezone = school_timezone(school.pk)
        day_start = datetime.combine(local_today, time.min, tzinfo=local_timezone)
        day_end = day_start + timedelta(days=1)
        attempts = CollectionAttempt.objects.filter(
            school=school,
            attempted_at__gte=day_start,
            attempted_at__lt=day_end,
        )
        successful = attempts.filter(status=CollectionAttempt.Status.SUCCESSFUL)
        outstanding = (
            Invoice.objects.filter(
                school=school,
                status__in=[
                    Invoice.Status.ISSUED,
                    Invoice.Status.PARTIALLY_PAID,
                    Invoice.Status.OVERDUE,
                ],
            ).aggregate(total=Sum("balance_due"))["total"]
            or ZERO
        )
        summaries.append(
            {
                "school_id": str(school.pk),
                "date": local_today.isoformat(),
                "successful_count": successful.count(),
                "successful_amount": str(
                    successful.aggregate(total=Sum("wallet_payment__amount"))[
                        "total"
                    ]
                    or ZERO
                ),
                "failed_count": attempts.filter(
                    status=CollectionAttempt.Status.FAILED
                ).count(),
                "outstanding_amount": str(outstanding),
            }
        )
    return summaries
