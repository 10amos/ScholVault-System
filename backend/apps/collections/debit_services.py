import hashlib
import uuid
from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.collections.exceptions import CollectionFailure
from apps.collections.models import (
    CollectionAttempt,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)
from apps.notifications.tasks import send_financial_notification
from apps.payments.wallet_invoice_services import pay_invoice_from_wallet
from apps.schools.models import SchoolSettings
from apps.wallets.models import Wallet


def _collection_wallet(plan):
    authorization = (
        PaymentAuthorization.objects.filter(payment_plan=plan)
        .order_by("-authorization_date")
        .first()
    )
    if authorization:
        return authorization.wallet
    return Wallet.objects.filter(school=plan.school, parent=plan.parent).first()


def _attempt_schedule_time(*, school_id, due_date):
    timezone_name = (
        SchoolSettings.objects.filter(school_id=school_id)
        .values_list("timezone", flat=True)
        .first()
        or "Africa/Lagos"
    )
    school_timezone = ZoneInfo(timezone_name)
    return datetime.combine(due_date, time.min, tzinfo=school_timezone)


@transaction.atomic
def _get_or_create_attempt(
    *,
    payment_plan_id,
    instalment_id,
    idempotency_key,
    scheduled_for=None,
):
    if not isinstance(idempotency_key, str) or not 8 <= len(idempotency_key) <= 100:
        raise ValidationError(
            {"Idempotency-Key": "Use a key between 8 and 100 characters."}
        )
    try:
        plan = (
            ParentPaymentPlan.objects.select_for_update(of=("self",))
            .select_related("school", "parent", "invoice")
            .get(pk=payment_plan_id)
        )
        instalment = PaymentInstalment.objects.select_for_update(of=("self",)).get(
            pk=instalment_id,
            school_id=plan.school_id,
            payment_plan=plan,
        )
    except (ParentPaymentPlan.DoesNotExist, PaymentInstalment.DoesNotExist) as exc:
        raise ValidationError("The payment plan or instalment was not found.") from exc

    existing = CollectionAttempt.objects.filter(
        school_id=plan.school_id,
        idempotency_key=idempotency_key,
    ).first()
    if existing is not None:
        if (
            existing.payment_plan_id != plan.pk
            or existing.instalment_id != instalment.pk
        ):
            raise ValidationError(
                {"Idempotency-Key": "This key is already used for another collection."}
            )
        return existing

    wallet = _collection_wallet(plan)
    if wallet is None:
        raise ValidationError("A school wallet is required to record this attempt.")
    attempt_number = (
        CollectionAttempt.objects.filter(
            payment_plan=plan,
            instalment=instalment,
        ).count()
        + 1
    )
    attempt = CollectionAttempt(
        school=plan.school,
        parent=plan.parent,
        student=plan.student,
        invoice=plan.invoice,
        wallet=wallet,
        payment_plan=plan,
        instalment=instalment,
        attempt_reference=f"COL-{uuid.uuid4().hex.upper()}",
        idempotency_key=idempotency_key,
        amount=instalment.amount_due,
        currency=plan.currency,
        attempt_number=attempt_number,
        scheduled_for=scheduled_for
        or _attempt_schedule_time(
            school_id=plan.school_id,
            due_date=instalment.due_date,
        ),
    )
    try:
        with transaction.atomic():
            attempt.full_clean()
            attempt.save()
    except IntegrityError:
        existing = CollectionAttempt.objects.filter(
            school_id=plan.school_id,
            idempotency_key=idempotency_key,
        ).first()
        if (
            existing is None
            or existing.payment_plan_id != plan.pk
            or existing.instalment_id != instalment.pk
        ):
            raise
        return existing
    return attempt


def execute_scheduled_collection(
    *,
    payment_plan_id,
    instalment_id,
    idempotency_key,
    scheduled_for=None,
):
    attempt = _get_or_create_attempt(
        payment_plan_id=payment_plan_id,
        instalment_id=instalment_id,
        idempotency_key=idempotency_key,
        scheduled_for=scheduled_for,
    )
    if attempt.status != CollectionAttempt.Status.PENDING:
        return attempt

    execution_started_at = timezone.now()
    try:
        with transaction.atomic():
            ParentPaymentPlan.objects.select_for_update(of=("self",)).get(
                pk=attempt.payment_plan_id,
                school_id=attempt.school_id,
            )
            PaymentInstalment.objects.select_for_update(of=("self",)).get(
                pk=attempt.instalment_id,
                school_id=attempt.school_id,
                payment_plan_id=attempt.payment_plan_id,
            )
            attempt = CollectionAttempt.objects.select_for_update(of=("self",)).get(
                pk=attempt.pk
            )
            if attempt.status != CollectionAttempt.Status.PENDING:
                return attempt
            attempt.status = CollectionAttempt.Status.PROCESSING
            attempt.attempted_at = execution_started_at
            attempt.save(update_fields=["status", "attempted_at", "updated_at"])

            payment = pay_invoice_from_wallet(
                wallet=attempt.wallet,
                invoice=attempt.invoice,
                amount=attempt.amount,
                idempotency_key=(
                    "COLL-"
                    + hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
                ),
                initiated_by=None,
                payment_plan_id=attempt.payment_plan_id,
                instalment_id=attempt.instalment_id,
            )
            attempt.status = CollectionAttempt.Status.SUCCESSFUL
            attempt.wallet_payment = payment
            attempt.completed_at = timezone.now()
            attempt.full_clean()
            attempt.save(
                update_fields=[
                    "status",
                    "wallet_payment",
                    "completed_at",
                    "updated_at",
                ]
            )
            return attempt
    except CollectionFailure as exc:
        reason = exc.reason
        valid_reasons = {value for value, _ in CollectionAttempt.FailureReason.choices}
        if reason not in valid_reasons:
            reason = CollectionAttempt.FailureReason.SYSTEM_ERROR
        with transaction.atomic():
            attempt = CollectionAttempt.objects.select_for_update(of=("self",)).get(
                pk=attempt.pk
            )
            attempt.status = CollectionAttempt.Status.FAILED
            attempt.failure_reason = reason
            attempt.attempted_at = execution_started_at
            attempt.completed_at = timezone.now()
            attempt.save(
                update_fields=[
                    "status",
                    "failure_reason",
                    "attempted_at",
                    "completed_at",
                    "updated_at",
                ]
            )
            transaction.on_commit(
                lambda: send_financial_notification.delay(
                    f"Scheduled school-fee collection failed — {attempt.school.name}",
                    (
                        f"A scheduled collection of {attempt.currency} "
                        f"{attempt.amount} for invoice "
                        f"{attempt.invoice.invoice_number} failed. "
                        f"Reason: {attempt.get_failure_reason_display()}. "
                        f"Reference: {attempt.attempt_reference}."
                    ),
                    [
                        attempt.parent.user.email,
                        *([attempt.school.email] if attempt.school.email else []),
                    ],
                ),
                robust=True,
            )
        return attempt
