import calendar
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.collections.models import (
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentInstalment,
)
from apps.invoices.models import Invoice
from apps.parents.models import ParentStudentRelationship
from apps.students.models import StudentEnrollment

CENT = Decimal("0.01")


def _policy_snapshot(policy):
    values = {
        field.name: (
            str(getattr(policy, f"{field.name}_id"))
            if field.is_relation
            else getattr(policy, field.name)
        )
        for field in policy._meta.concrete_fields
        if field.name not in {"id", "created_at", "updated_at"}
    }
    values["applicable_classes"] = sorted(
        str(class_id)
        for class_id in policy.applicable_classes.values_list("pk", flat=True)
    )
    return values


@transaction.atomic
def create_fee_collection_policy(*, school, actor, applicable_classes, **values):
    policy = FeeCollectionPolicy(
        school=school,
        created_by=actor,
        **values,
    )
    policy.full_clean()
    policy.save()
    policy.applicable_classes.set(applicable_classes)
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=policy,
        new_values=_policy_snapshot(policy),
    )
    return policy


@transaction.atomic
def update_fee_collection_policy(*, policy_id, school, actor, values):
    policy = FeeCollectionPolicy.objects.select_for_update().get(
        pk=policy_id,
        school=school,
    )
    previous_values = _policy_snapshot(policy)
    classes = values.pop("applicable_classes", None)
    new_status = values.pop("status", None)
    if policy.status != FeeCollectionPolicy.Status.DRAFT and values:
        raise ValidationError(
            "Collection settings cannot be edited after a policy is scheduled."
        )
    if new_status is not None:
        _validate_status_change(policy.status, new_status)
        policy.status = new_status
    for field, value in values.items():
        setattr(policy, field, value)
    policy.full_clean()
    policy.save()
    if classes is not None:
        policy.applicable_classes.set(classes)
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=policy,
        previous_values=previous_values,
        new_values=_policy_snapshot(policy),
    )
    return policy


def _validate_status_change(current, new):
    allowed = {
        FeeCollectionPolicy.Status.DRAFT: {
            FeeCollectionPolicy.Status.SCHEDULED,
            FeeCollectionPolicy.Status.CANCELLED,
        },
        FeeCollectionPolicy.Status.SCHEDULED: {
            FeeCollectionPolicy.Status.ACTIVE,
            FeeCollectionPolicy.Status.PAUSED,
            FeeCollectionPolicy.Status.CANCELLED,
        },
        FeeCollectionPolicy.Status.ACTIVE: {
            FeeCollectionPolicy.Status.PAUSED,
            FeeCollectionPolicy.Status.COMPLETED,
            FeeCollectionPolicy.Status.CANCELLED,
        },
        FeeCollectionPolicy.Status.PAUSED: {
            FeeCollectionPolicy.Status.ACTIVE,
            FeeCollectionPolicy.Status.CANCELLED,
        },
    }
    if new not in allowed.get(current, set()):
        raise ValidationError(
            {"status": f"A policy cannot change from {current} to {new}."}
        )


@transaction.atomic
def pause_fee_collection_policy(*, policy_id, school, actor):
    policy = FeeCollectionPolicy.objects.select_for_update().get(
        pk=policy_id,
        school=school,
    )
    if policy.status == FeeCollectionPolicy.Status.PAUSED:
        return policy
    previous_values = _policy_snapshot(policy)
    _validate_status_change(policy.status, FeeCollectionPolicy.Status.PAUSED)
    policy.status = FeeCollectionPolicy.Status.PAUSED
    policy.save(update_fields=["status", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=policy,
        previous_values=previous_values,
        new_values=_policy_snapshot(policy),
    )
    return policy


@transaction.atomic
def resume_fee_collection_policy(*, policy_id, school, actor):
    policy = FeeCollectionPolicy.objects.select_for_update().get(
        pk=policy_id,
        school=school,
    )
    if policy.status != FeeCollectionPolicy.Status.PAUSED:
        raise ValidationError("Only a paused collection policy can be resumed.")
    try:
        local_today = timezone.localdate(timezone=ZoneInfo(school.settings.timezone))
    except (AttributeError, ZoneInfoNotFoundError) as exc:
        raise ValidationError("The school's configured timezone is invalid.") from exc
    if local_today < policy.collection_start_date:
        new_status = FeeCollectionPolicy.Status.SCHEDULED
    elif local_today <= policy.collection_due_date:
        new_status = FeeCollectionPolicy.Status.ACTIVE
    else:
        raise ValidationError("The collection window has ended.")
    previous_values = _policy_snapshot(policy)
    _validate_status_change(policy.status, new_status)
    policy.status = new_status
    policy.save(update_fields=["status", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=policy,
        previous_values=previous_values,
        new_values=_policy_snapshot(policy),
    )
    return policy


def _add_months(value, months):
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _split_amount(total, count):
    base = (total / count).quantize(CENT, rounding=ROUND_DOWN)
    amounts = [base] * (count - 1)
    amounts.append(total - sum(amounts, Decimal("0.00")))
    return amounts


def _build_schedule(*, policy, frequency, count, custom_schedule, total_amount):
    if frequency != policy.collection_frequency:
        raise ValidationError(
            {"frequency": "The selected schedule must match the collection policy."}
        )
    if frequency == ParentPaymentPlan.Frequency.CUSTOM:
        if not custom_schedule:
            raise ValidationError(
                {"instalments": "A custom schedule requires instalment entries."}
            )
        schedule = [
            {
                "due_date": item["due_date"],
                "amount_due": Decimal(item["amount_due"]).quantize(CENT),
            }
            for item in custom_schedule
        ]
        if count is not None and count != len(schedule):
            raise ValidationError(
                {"instalment_count": "The count must match the custom schedule."}
            )
    else:
        if custom_schedule:
            raise ValidationError(
                {"instalments": "Custom instalments require CUSTOM frequency."}
            )
        if frequency in {
            ParentPaymentPlan.Frequency.ONE_TIME,
            ParentPaymentPlan.Frequency.TERMLY,
        }:
            if count not in (None, 1):
                raise ValidationError(
                    {"instalment_count": "This frequency accepts one instalment."}
                )
            count = 1
        if count is None or not 1 <= count <= 24:
            raise ValidationError(
                {"instalment_count": "Choose between 1 and 24 instalments."}
            )
        if frequency == ParentPaymentPlan.Frequency.ONE_TIME and count != 1:
            raise ValidationError(
                {"instalment_count": "Full payment uses one instalment."}
            )
        if frequency == ParentPaymentPlan.Frequency.WEEKLY:
            due_dates = [
                policy.first_collection_date + timedelta(days=7 * index)
                for index in range(count)
            ]
        elif frequency == ParentPaymentPlan.Frequency.MONTHLY:
            due_dates = [
                _add_months(policy.first_collection_date, index)
                for index in range(count)
            ]
        else:
            due_dates = [policy.first_collection_date]
        schedule = [
            {"due_date": due_date, "amount_due": amount}
            for due_date, amount in zip(
                due_dates,
                _split_amount(total_amount, count),
                strict=True,
            )
        ]

    if not 1 <= len(schedule) <= 24:
        raise ValidationError(
            {"instalments": "A payment plan must contain 1 to 24 instalments."}
        )
    previous_due_date = None
    for item in schedule:
        if item["amount_due"] <= 0:
            raise ValidationError(
                {"instalments": "Instalment amounts must be positive."}
            )
        if previous_due_date and item["due_date"] <= previous_due_date:
            raise ValidationError(
                {"instalments": "Instalment due dates must be strictly increasing."}
            )
        if not (
            policy.collection_start_date
            <= item["due_date"]
            <= policy.collection_due_date
        ):
            raise ValidationError(
                {
                    "instalments": (
                        "Instalment due dates must be within the policy window."
                    )
                }
            )
        previous_due_date = item["due_date"]
    if (
        sum(
            (item["amount_due"] for item in schedule),
            Decimal("0.00"),
        )
        != total_amount
    ):
        raise ValidationError(
            {"instalments": "Instalment amounts must equal the invoice balance."}
        )
    if not policy.allow_installments and len(schedule) > 1:
        raise ValidationError(
            {"instalments": "This collection policy does not allow instalments."}
        )
    return schedule


@transaction.atomic
def create_parent_payment_plan(
    *,
    school,
    actor,
    invoice_id,
    collection_policy_id,
    frequency,
    instalment_count=None,
    custom_schedule=None,
):
    from apps.parents.models import Parent

    parent = Parent.objects.filter(school=school, user=actor).first()
    if parent is None:
        raise ValidationError("The signed-in parent has no profile in this school.")
    policy = (
        FeeCollectionPolicy.objects.select_for_update()
        .prefetch_related("applicable_classes")
        .filter(
            pk=collection_policy_id,
            school=school,
            status__in=[
                FeeCollectionPolicy.Status.SCHEDULED,
                FeeCollectionPolicy.Status.ACTIVE,
            ],
        )
        .first()
    )
    if policy is None:
        raise ValidationError("This collection policy is not available.")
    try:
        invoice = (
            Invoice.objects.select_for_update()
            .select_related("student", "parent", "academic_session", "term")
            .get(pk=invoice_id, school=school, parent=parent)
        )
    except Invoice.DoesNotExist as exc:
        raise ValidationError("The invoice is not available to this parent.") from exc
    if not ParentStudentRelationship.objects.filter(
        school=school,
        parent=parent,
        student=invoice.student,
    ).exists():
        raise ValidationError("The parent is not linked to this invoice's student.")
    if (
        invoice.status
        not in {
            Invoice.Status.ISSUED,
            Invoice.Status.PARTIALLY_PAID,
            Invoice.Status.OVERDUE,
        }
        or invoice.balance_due <= 0
    ):
        raise ValidationError("The invoice has no eligible outstanding balance.")
    if (
        invoice.academic_session_id != policy.academic_session_id
        or invoice.term_id != policy.term_id
    ):
        raise ValidationError("The policy period does not match the invoice.")
    invoice_categories = set(
        invoice.items.values_list("fee_category_id", flat=True).distinct()
    )
    if invoice_categories != {policy.fee_category_id}:
        raise ValidationError(
            "The policy fee category must be the invoice's only fee category."
        )
    enrollment = StudentEnrollment.objects.filter(
        school=school,
        student=invoice.student,
        academic_session=policy.academic_session,
        status=StudentEnrollment.Status.ENROLLED,
    ).first()
    if enrollment is None:
        raise ValidationError("The student is not currently enrolled for this session.")
    applicable_class_ids = set(policy.applicable_classes.values_list("pk", flat=True))
    if applicable_class_ids and enrollment.class_level_id not in applicable_class_ids:
        raise ValidationError("The policy does not apply to the student's class.")

    total_amount = invoice.balance_due.quantize(CENT)
    schedule = _build_schedule(
        policy=policy,
        frequency=frequency,
        count=instalment_count,
        custom_schedule=custom_schedule or [],
        total_amount=total_amount,
    )
    plan = ParentPaymentPlan(
        school=school,
        parent=parent,
        student=invoice.student,
        invoice=invoice,
        collection_policy=policy,
        total_amount=total_amount,
        amount_paid=Decimal("0.00"),
        outstanding_amount=total_amount,
        currency=school.settings.currency,
        instalment_count=len(schedule),
        frequency=frequency,
        start_date=schedule[0]["due_date"],
        end_date=schedule[-1]["due_date"],
        next_collection_date=schedule[0]["due_date"],
        status=ParentPaymentPlan.Status.PENDING,
        created_by=actor,
    )
    plan.full_clean()
    plan.save()
    PaymentInstalment.objects.bulk_create(
        [
            PaymentInstalment(
                school=school,
                payment_plan=plan,
                instalment_number=index,
                amount_due=item["amount_due"],
                due_date=item["due_date"],
            )
            for index, item in enumerate(schedule, start=1)
        ]
    )
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=plan,
        new_values={
            "invoice_id": str(invoice.pk),
            "collection_policy_id": str(policy.pk),
            "total_amount": total_amount,
            "frequency": frequency,
            "instalments": [
                {
                    "number": index,
                    "due_date": item["due_date"],
                    "amount_due": item["amount_due"],
                }
                for index, item in enumerate(schedule, start=1)
            ],
            "status": plan.status,
        },
    )
    return plan
