import uuid
from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.ledger.models import LedgerJournal
from apps.payments.models import (
    PaymentIntent,
    ReconciliationItem,
    ReconciliationRun,
)


def _provider_status(value):
    normalized = str(value).strip().lower()
    return {
        "success": PaymentIntent.Status.SUCCESSFUL,
        "successful": PaymentIntent.Status.SUCCESSFUL,
        "failed": PaymentIntent.Status.FAILED,
        "abandoned": PaymentIntent.Status.ABANDONED,
        "pending": PaymentIntent.Status.PENDING,
        "processing": PaymentIntent.Status.PENDING,
        "ongoing": PaymentIntent.Status.PENDING,
    }.get(normalized, "UNKNOWN")


@transaction.atomic
def run_reconciliation(
    *,
    school,
    provider=PaymentIntent.Provider.PAYSTACK,
    start_date,
    end_date,
    provider_transactions,
    initiated_by,
):
    if end_date < start_date:
        raise ValidationError({"end_date": "End date must be on or after start date."})
    if len(provider_transactions) > 10000:
        raise ValidationError(
            {"provider_transactions": "A reconciliation run is limited to 10,000 rows."}
        )

    start_at = timezone.make_aware(datetime.combine(start_date, time.min))
    end_at = timezone.make_aware(
        datetime.combine(end_date + timedelta(days=1), time.min)
    )
    intents = list(
        PaymentIntent.objects.filter(
            school=school,
            provider=provider,
            created_at__gte=start_at,
            created_at__lt=end_at,
        ).order_by("created_at", "pk")
    )
    intent_by_reference = {}
    for intent in intents:
        intent_by_reference[intent.reference] = intent
        if intent.provider_reference:
            intent_by_reference[intent.provider_reference] = intent
    run = ReconciliationRun.objects.create(
        school=school,
        provider=provider,
        run_reference=f"RECON-{uuid.uuid4().hex.upper()}",
        start_date=start_date,
        end_date=end_date,
        status=ReconciliationRun.Status.RUNNING,
        total_provider_transactions=len(provider_transactions),
        total_internal_transactions=len(intents),
        initiated_by=initiated_by,
    )
    references = Counter(
        str(row.get("reference", "")).strip()
        for row in provider_transactions
        if row.get("reference")
    )
    transaction_ids = Counter(
        str(row.get("transaction_id", "")).strip()
        for row in provider_transactions
        if row.get("transaction_id") not in (None, "")
    )
    matched_internal_ids = set()
    matched = 0
    unmatched = 0
    discrepancies = 0

    for row in provider_transactions:
        provider_reference = str(row.get("reference", "")).strip()[:100]
        provider_transaction_id = str(row.get("transaction_id", "")).strip()[:100]
        internal = intent_by_reference.get(provider_reference)
        reasons = []
        is_duplicate = (provider_reference and references[provider_reference] > 1) or (
            provider_transaction_id and transaction_ids[provider_transaction_id] > 1
        )
        provider_amount = Decimal(row["amount"]).quantize(Decimal("0.01"))
        provider_currency = str(row.get("currency", "")).upper()[:3]
        raw_status = str(row.get("status", ""))[:24]
        normalized_status = _provider_status(raw_status)
        if is_duplicate:
            match_status = ReconciliationItem.MatchStatus.DUPLICATE
            reasons.append(
                "Provider reference or transaction ID appears more than once."
            )
            unmatched += 1
        elif internal is None:
            match_status = ReconciliationItem.MatchStatus.UNMATCHED_PROVIDER
            reasons.append(
                "No internal payment intent matches this provider reference."
            )
            unmatched += 1
        else:
            matched_internal_ids.add(internal.pk)
            internal_status = internal.status
            internal_journal_exists = (
                LedgerJournal.objects.filter(
                    reference=f"{internal.provider}:{internal.reference}",
                    status=LedgerJournal.Status.POSTED,
                ).exists()
                if internal_status == PaymentIntent.Status.SUCCESSFUL
                else True
            )
            if provider_amount != internal.amount:
                reasons.append("Provider and internal amounts differ.")
            if provider_currency != internal.currency:
                reasons.append("Provider and internal currencies differ.")
            if normalized_status == "UNKNOWN" or normalized_status != internal_status:
                reasons.append("Provider and internal statuses differ.")
            if not internal_journal_exists:
                reasons.append(
                    "Successful payment intent has no posted deposit journal."
                )
            if reasons:
                match_status = ReconciliationItem.MatchStatus.DISCREPANCY
                discrepancies += 1
            else:
                match_status = ReconciliationItem.MatchStatus.MATCHED
                matched += 1

        ReconciliationItem.objects.create(
            school=school,
            reconciliation_run=run,
            provider_reference=provider_reference,
            provider_transaction_id=provider_transaction_id,
            internal_reference=internal.reference if internal else "",
            provider_amount=provider_amount,
            internal_amount=internal.amount if internal else None,
            currency=provider_currency,
            provider_status=raw_status,
            internal_status=internal.status if internal else "",
            match_status=match_status,
            discrepancy_reason=" ".join(reasons),
        )

    for intent in intents:
        if intent.pk in matched_internal_ids:
            continue
        internal_journal_missing = (
            intent.status == PaymentIntent.Status.SUCCESSFUL
            and not LedgerJournal.objects.filter(
                reference=f"{intent.provider}:{intent.reference}",
                status=LedgerJournal.Status.POSTED,
            ).exists()
        )
        reason = (
            "Successful payment intent has no posted deposit journal."
            if internal_journal_missing
            else "No provider record was supplied for this internal payment."
        )
        match_status = (
            ReconciliationItem.MatchStatus.DISCREPANCY
            if internal_journal_missing
            else ReconciliationItem.MatchStatus.UNMATCHED_INTERNAL
        )
        ReconciliationItem.objects.create(
            school=school,
            reconciliation_run=run,
            internal_reference=intent.reference,
            internal_amount=intent.amount,
            currency=intent.currency,
            internal_status=intent.status,
            match_status=match_status,
            discrepancy_reason=reason,
        )
        if internal_journal_missing:
            discrepancies += 1
        else:
            unmatched += 1

    run.matched_transactions = matched
    run.unmatched_transactions = unmatched
    run.discrepancies = discrepancies
    run.status = ReconciliationRun.Status.COMPLETED
    run.completed_at = timezone.now()
    run.save(
        update_fields=[
            "matched_transactions",
            "unmatched_transactions",
            "discrepancies",
            "status",
            "completed_at",
            "updated_at",
        ]
    )
    record_audit_log(
        school=school,
        user=initiated_by,
        action=AuditLog.Action.CREATE,
        instance=run,
        new_values={
            "run_reference": run.run_reference,
            "start_date": start_date,
            "end_date": end_date,
            "provider_transactions": len(provider_transactions),
            "matched": matched,
            "unmatched": unmatched,
            "discrepancies": discrepancies,
        },
    )
    return run


@transaction.atomic
def resolve_reconciliation_item(
    *,
    item_id,
    school,
    resolved_by,
    resolution_status,
    note,
):
    item = (
        ReconciliationItem.objects.select_for_update()
        .select_related("reconciliation_run")
        .get(pk=item_id, school=school)
    )
    if item.resolution_status != ReconciliationItem.ResolutionStatus.OPEN:
        raise ValidationError("This reconciliation item is already resolved.")
    if resolution_status not in {
        ReconciliationItem.ResolutionStatus.RESOLVED,
        ReconciliationItem.ResolutionStatus.IGNORED,
    }:
        raise ValidationError({"resolution_status": "Choose RESOLVED or IGNORED."})
    if not note.strip():
        raise ValidationError({"note": "A resolution note is required."})
    item.resolution_status = resolution_status
    item.resolution_note = note[:500]
    item.resolved_by = resolved_by
    item.resolved_at = timezone.now()
    item.save(
        update_fields=[
            "resolution_status",
            "resolution_note",
            "resolved_by",
            "resolved_at",
            "updated_at",
        ]
    )
    record_audit_log(
        school=school,
        user=resolved_by,
        action=AuditLog.Action.UPDATE,
        instance=item,
        previous_values={"resolution_status": "OPEN"},
        new_values={
            "resolution_status": item.resolution_status,
            "resolution_note": item.resolution_note,
            "reconciliation_run_id": str(item.reconciliation_run_id),
        },
    )
    return item
