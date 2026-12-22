import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.collections.models import (
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
)
from apps.invoices.models import Invoice
from apps.notifications.tasks import send_financial_notification
from apps.parents.models import ParentStudentRelationship
from apps.wallets.models import Wallet

AUTHORIZATION_TERMS_VERSION = "phase6-v1"
AUTHORIZATION_TERMS = (
    "I authorize ScholVault to debit my selected school wallet for the "
    "instalments and dates shown in this payment plan. I can withdraw this "
    "authorization to stop future scheduled collections."
)


@transaction.atomic
def authorize_parent_payment_plan(
    *,
    payment_plan_id,
    school,
    actor,
    confirmed,
    terms_version,
):
    if confirmed is not True:
        raise ValidationError(
            {"confirmed": "Explicit parent confirmation is required."}
        )
    if terms_version != AUTHORIZATION_TERMS_VERSION:
        raise ValidationError(
            {"terms_version": "Review and accept the current authorization terms."}
        )
    try:
        plan = (
            ParentPaymentPlan.objects.select_for_update()
            .select_related("parent", "invoice", "collection_policy")
            .get(
                pk=payment_plan_id,
                school=school,
                parent__user=actor,
            )
        )
    except ParentPaymentPlan.DoesNotExist as exc:
        raise ValidationError("Payment plan not found for this parent.") from exc
    if plan.status not in {
        ParentPaymentPlan.Status.PENDING,
        ParentPaymentPlan.Status.PAUSED,
        ParentPaymentPlan.Status.ACTIVE,
    }:
        raise ValidationError("Only a pending or paused plan can be authorized.")
    if plan.collection_policy.status not in {
        FeeCollectionPolicy.Status.SCHEDULED,
        FeeCollectionPolicy.Status.ACTIVE,
    }:
        raise ValidationError("The collection policy is not available.")
    if not ParentStudentRelationship.objects.filter(
        school=school,
        parent=plan.parent,
        student=plan.student,
    ).exists():
        raise ValidationError("The parent is no longer linked to this student.")
    invoice = Invoice.objects.filter(pk=plan.invoice_id, school=school).first()
    if invoice is None or invoice.balance_due <= 0:
        raise ValidationError("The invoice has no outstanding balance.")
    if invoice.balance_due < plan.outstanding_amount:
        raise ValidationError(
            "The invoice balance changed after plan creation. Cancel this plan "
            "and create a new plan for the current balance."
        )
    wallet = Wallet.objects.filter(school=school, parent=plan.parent).first()
    if wallet is None or wallet.status != Wallet.Status.ACTIVE:
        raise ValidationError("An active school wallet is required to authorize.")
    active_authorization = plan.authorizations.filter(
        authorization_status__in=[
            PaymentAuthorization.Status.PENDING,
            PaymentAuthorization.Status.AUTHORIZED,
            PaymentAuthorization.Status.SUSPENDED,
        ]
    ).first()
    if active_authorization is not None:
        if (
            active_authorization.authorization_status
            == PaymentAuthorization.Status.AUTHORIZED
            and active_authorization.terms_version == AUTHORIZATION_TERMS_VERSION
            and active_authorization.consent_record.get("confirmed_by_user_id")
            == str(actor.pk)
        ):
            return active_authorization
        raise ValidationError("This plan already has a current authorization.")

    authorized_at = timezone.now()
    instalments = list(
        plan.instalments.order_by("instalment_number").values(
            "instalment_number",
            "due_date",
            "amount_due",
        )
    )
    consent_record = {
        "terms_version": AUTHORIZATION_TERMS_VERSION,
        "terms": AUTHORIZATION_TERMS,
        "confirmed": True,
        "confirmed_by_user_id": str(actor.pk),
        "confirmed_at": authorized_at.isoformat(),
        "school_id": str(school.pk),
        "parent_id": str(plan.parent_id),
        "wallet_id": str(wallet.pk),
        "payment_plan_id": str(plan.pk),
        "invoice_id": str(invoice.pk),
        "invoice_number": invoice.invoice_number,
        "authorized_amount": str(plan.outstanding_amount),
        "currency": plan.currency,
        "frequency": plan.frequency,
        "instalments": [
            {
                "number": item["instalment_number"],
                "due_date": item["due_date"].isoformat(),
                "amount_due": str(item["amount_due"]),
            }
            for item in instalments
        ],
    }
    authorization = PaymentAuthorization(
        school=school,
        parent=plan.parent,
        wallet=wallet,
        payment_plan=plan,
        authorization_reference=f"AUTH-{uuid.uuid4().hex.upper()}",
        authorization_status=PaymentAuthorization.Status.AUTHORIZED,
        authorized_amount=plan.outstanding_amount,
        currency=plan.currency,
        collection_frequency=plan.frequency,
        authorization_date=authorized_at,
        expiry_date=plan.collection_policy.collection_due_date,
        authorization_method=PaymentAuthorization.Method.IN_APP,
        terms_version=AUTHORIZATION_TERMS_VERSION,
        consent_record=consent_record,
    )
    authorization.full_clean()
    authorization.save()
    previous_plan_status = plan.status
    plan.status = ParentPaymentPlan.Status.ACTIVE
    plan.save(update_fields=["status", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=authorization,
        new_values={
            "authorization_reference": authorization.authorization_reference,
            "payment_plan_id": str(plan.pk),
            "wallet_id": str(wallet.pk),
            "authorized_amount": authorization.authorized_amount,
            "frequency": authorization.collection_frequency,
            "terms_version": authorization.terms_version,
            "consent_record": consent_record,
        },
    )
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=plan,
        previous_values={"status": previous_plan_status},
        new_values={"status": plan.status},
    )
    transaction.on_commit(
        lambda: send_financial_notification.delay(
            f"Automatic fee payment authorized — {school.name}",
            (
                f"You authorized {plan.currency} {plan.outstanding_amount} for "
                f"invoice {invoice.invoice_number} using your wallet. "
                f"Authorization reference: {authorization.authorization_reference}."
            ),
            [plan.parent.user.email],
        ),
        robust=True,
    )
    return authorization


@transaction.atomic
def withdraw_payment_authorization(*, authorization_id, school, actor):
    lookup = PaymentAuthorization.objects.filter(
        pk=authorization_id,
        school=school,
        parent__user=actor,
    ).values("payment_plan_id")
    payment_plan_id = lookup.values_list("payment_plan_id", flat=True).first()
    if payment_plan_id is None:
        raise ValidationError("Payment authorization not found for this parent.")
    plan = ParentPaymentPlan.objects.select_for_update().get(
        pk=payment_plan_id,
        school=school,
    )
    authorization = PaymentAuthorization.objects.select_for_update().get(
        pk=authorization_id,
        school=school,
        payment_plan=plan,
    )
    if authorization.authorization_status == PaymentAuthorization.Status.WITHDRAWN:
        return authorization
    if authorization.authorization_status not in {
        PaymentAuthorization.Status.PENDING,
        PaymentAuthorization.Status.AUTHORIZED,
        PaymentAuthorization.Status.SUSPENDED,
    }:
        raise ValidationError("This authorization cannot be withdrawn.")
    previous_status = authorization.authorization_status
    authorization.authorization_status = PaymentAuthorization.Status.WITHDRAWN
    authorization.withdrawn_at = timezone.now()
    authorization.save(
        update_fields=["authorization_status", "withdrawn_at", "updated_at"]
    )
    if plan.status in {
        ParentPaymentPlan.Status.PENDING,
        ParentPaymentPlan.Status.ACTIVE,
    }:
        previous_plan_status = plan.status
        plan.status = ParentPaymentPlan.Status.PAUSED
        plan.save(update_fields=["status", "updated_at"])
        record_audit_log(
            school=school,
            user=actor,
            action=AuditLog.Action.UPDATE,
            instance=plan,
            previous_values={"status": previous_plan_status},
            new_values={"status": plan.status},
        )
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=authorization,
        previous_values={"authorization_status": previous_status},
        new_values={
            "authorization_status": authorization.authorization_status,
            "withdrawn_at": authorization.withdrawn_at,
        },
    )
    return authorization
