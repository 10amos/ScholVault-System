import csv
import uuid
from decimal import Decimal
from io import StringIO

from django.db.models import Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils.dateparse import parse_date

from apps.academics.models import AcademicSession, Term
from apps.audit.models import AuditLog
from apps.fees.models import FeeCategory
from apps.invoices.models import Invoice, InvoiceItem
from apps.ledger.models import LedgerAccount, LedgerEntry, LedgerJournal
from apps.parents.models import Parent
from apps.payments.models import (
    InvoicePaymentAllocation,
    PaymentIntent,
    ReconciliationItem,
    Refund,
)
from apps.students.models import Student
from apps.wallets.models import Wallet

ZERO = Decimal("0.00")
MAX_REPORT_ROWS = 10000


class ReportLimitExceeded(ValueError):
    pass


REPORT_TYPES = {
    "transactions",
    "daily",
    "monthly",
    "deposits",
    "wallet-liabilities",
    "invoice-payments",
    "refunds",
    "outstanding-invoices",
    "reconciliation",
    "provider-fees",
    "school-settlement",
}
CSV_FIELDS = {
    "transactions": (
        "posted_at",
        "reference",
        "transaction_type",
        "amount",
        "currency",
        "status",
        "description",
    ),
    "daily": ("day", "transaction_type", "currency", "amount"),
    "monthly": ("month", "transaction_type", "currency", "amount"),
    "deposits": (
        "created_at",
        "reference",
        "provider_reference",
        "parent_id",
        "amount",
        "currency",
        "status",
    ),
    "wallet-liabilities": ("wallet_id", "parent_id", "currency", "status", "balance"),
    "invoice-payments": (
        "paid_at",
        "invoice_number",
        "parent_id",
        "student_id",
        "reference",
        "payment_method",
        "amount",
        "currency",
    ),
    "refunds": (
        "refund_reference",
        "requested_at",
        "processed_at",
        "parent_id",
        "invoice_id",
        "amount",
        "currency",
        "status",
        "reason",
    ),
    "outstanding-invoices": (
        "invoice_number",
        "parent_id",
        "student_id",
        "academic_session_id",
        "term_id",
        "total_amount",
        "amount_paid",
        "balance_due",
        "status",
        "due_date",
    ),
    "reconciliation": (
        "run_reference",
        "provider_reference",
        "internal_reference",
        "provider_amount",
        "internal_amount",
        "currency",
        "provider_status",
        "internal_status",
        "match_status",
        "resolution_status",
        "discrepancy_reason",
    ),
    "provider-fees": (
        "posted_at",
        "reference",
        "transaction_type",
        "amount",
        "currency",
        "status",
        "description",
    ),
    "school-settlement": (
        "posted_at",
        "journal_reference",
        "account_code",
        "side",
        "amount",
        "currency",
    ),
}


def _date_range(queryset, field, start_date, end_date):
    if start_date:
        queryset = queryset.filter(**{f"{field}__date__gte": start_date})
    if end_date:
        queryset = queryset.filter(**{f"{field}__date__lte": end_date})
    return queryset


def _scope_invoices(queryset, filters, school):
    for key in ("academic_session", "term", "parent", "student"):
        if filters.get(key):
            queryset = queryset.filter(**{f"{key}_id": filters[key]})
    if filters.get("fee_category"):
        matching_invoice_ids = InvoiceItem.objects.filter(
            school=school,
            fee_category_id=filters["fee_category"],
        ).values("invoice_id")
        queryset = queryset.filter(pk__in=matching_invoice_ids)
    return queryset


def _apply_journal_filters(queryset, filters):
    if filters.get("transaction_type"):
        queryset = queryset.filter(transaction_type=filters["transaction_type"])
    if filters.get("parent"):
        queryset = queryset.filter(
            Q(parent_id=filters["parent"]) | Q(wallet__parent_id=filters["parent"])
        )
    if filters.get("provider"):
        queryset = queryset.filter(metadata__provider=filters["provider"])
    if filters.get("status") and filters["status"] != LedgerJournal.Status.POSTED:
        queryset = queryset.none()
    return queryset


def _amount(queryset, field="amount"):
    return queryset.aggregate(total=Sum(field))["total"] or ZERO


def _ledger_balance(school, account_kind):
    entries = LedgerEntry.objects.filter(
        account__school=school,
        account__kind=account_kind,
        journal__status=LedgerJournal.Status.POSTED,
    )
    credits = (
        entries.filter(side=LedgerEntry.Side.CREDIT).aggregate(total=Sum("amount"))[
            "total"
        ]
        or ZERO
    )
    debits = (
        entries.filter(side=LedgerEntry.Side.DEBIT).aggregate(total=Sum("amount"))[
            "total"
        ]
        or ZERO
    )
    return credits - debits


def financial_overview(*, school, filters):
    journals = LedgerJournal.objects.filter(
        school=school,
        status=LedgerJournal.Status.POSTED,
    )
    journals = _date_range(
        journals, "posted_at", filters.get("date_from"), filters.get("date_to")
    )
    journals = _apply_journal_filters(journals, filters)
    if any(
        filters.get(key)
        for key in ("student", "academic_session", "term", "fee_category")
    ):
        scoped_invoices = _scope_invoices(
            Invoice.objects.filter(school=school),
            filters,
            school,
        )
        journals = journals.filter(
            metadata__invoice_id__in=scoped_invoices.values("pk")
        )
    intents = PaymentIntent.objects.filter(school=school)
    intents = _date_range(
        intents, "created_at", filters.get("date_from"), filters.get("date_to")
    )
    if filters.get("provider"):
        intents = intents.filter(provider=filters["provider"])
    if filters.get("status"):
        intents = intents.filter(status=filters["status"])
    allocations = InvoicePaymentAllocation.objects.filter(school=school)
    allocations = _date_range(
        allocations,
        "paid_at",
        filters.get("date_from"),
        filters.get("date_to"),
    )
    refunds = Refund.objects.filter(school=school, status=Refund.Status.SUCCESSFUL)
    refunds = _date_range(
        refunds,
        "processed_at",
        filters.get("date_from"),
        filters.get("date_to"),
    )
    invoices = Invoice.objects.filter(school=school).exclude(
        status__in=[Invoice.Status.PAID, Invoice.Status.CANCELLED, Invoice.Status.DRAFT]
    )
    invoices = _scope_invoices(invoices, filters, school)
    if filters.get("parent"):
        allocations = allocations.filter(invoice__parent_id=filters["parent"])
        intents = intents.filter(parent_id=filters["parent"])
        refunds = refunds.filter(parent_id=filters["parent"])
    if filters.get("student"):
        allocations = allocations.filter(invoice__student_id=filters["student"])
        refunds = refunds.filter(invoice__student_id=filters["student"])
    if filters.get("academic_session"):
        allocations = allocations.filter(
            invoice__academic_session_id=filters["academic_session"]
        )
        refunds = refunds.filter(
            invoice__academic_session_id=filters["academic_session"]
        )
    if filters.get("term"):
        allocations = allocations.filter(invoice__term_id=filters["term"])
        refunds = refunds.filter(invoice__term_id=filters["term"])

    wallet_liability = _ledger_balance(
        school,
        LedgerAccount.Kind.PARENT_WALLET_LIABILITY,
    )
    settlement_liability = _ledger_balance(
        school,
        LedgerAccount.Kind.SCHOOL_SETTLEMENT_PAYABLE,
    )
    invoice_payment_total = _amount(allocations)
    refund_total = _amount(refunds)
    return {
        "school_id": str(school.pk),
        "total_wallet_deposits": str(
            _amount(
                journals.filter(transaction_type=LedgerJournal.TransactionType.DEPOSIT)
            )
        ),
        "parent_wallet_liabilities": str(wallet_liability),
        "total_invoice_payments": str(invoice_payment_total - refund_total),
        "total_outstanding_invoices": str(_amount(invoices, "balance_due")),
        "total_refunds": str(refund_total),
        "pending_payments": intents.filter(status=PaymentIntent.Status.PENDING).count(),
        "failed_payments": intents.filter(
            status__in=[PaymentIntent.Status.FAILED, PaymentIntent.Status.ABANDONED]
        ).count(),
        "unreconciled_transactions": ReconciliationItem.objects.filter(
            school=school,
            resolution_status=ReconciliationItem.ResolutionStatus.OPEN,
        ).count(),
        "payment_processing_charges": str(
            _amount(
                journals.filter(
                    transaction_type=LedgerJournal.TransactionType.PAYMENT_CHARGE
                )
            )
        ),
        "school_settlement_liabilities": str(settlement_liability),
        "net_collection_activity": str(invoice_payment_total - refund_total),
        "currency": "NGN",
    }


def _report_rows(*, school, report_type, filters):
    start_date, end_date = filters.get("date_from"), filters.get("date_to")
    if report_type in {"transactions", "provider-fees"}:
        queryset = LedgerJournal.objects.filter(
            school=school,
            status=LedgerJournal.Status.POSTED,
        ).order_by("-posted_at")
        queryset = _date_range(queryset, "posted_at", start_date, end_date)
        queryset = _apply_journal_filters(queryset, filters)
        if report_type == "provider-fees":
            queryset = queryset.filter(
                transaction_type=LedgerJournal.TransactionType.PAYMENT_CHARGE
            )
        return [
            {
                "posted_at": row.posted_at.isoformat() if row.posted_at else "",
                "reference": row.reference,
                "transaction_type": row.transaction_type,
                "amount": str(row.amount),
                "currency": row.currency,
                "status": row.status,
                "description": row.description,
            }
            for row in queryset[: MAX_REPORT_ROWS + 1]
        ]
    if report_type in {"daily", "monthly"}:
        queryset = LedgerJournal.objects.filter(
            school=school,
            status=LedgerJournal.Status.POSTED,
        )
        queryset = _date_range(queryset, "posted_at", start_date, end_date)
        queryset = _apply_journal_filters(queryset, filters)
        date_group = "day" if report_type == "daily" else "month"
        queryset = queryset.annotate(
            period=(
                TruncMonth("posted_at")
                if report_type == "monthly"
                else TruncDate("posted_at")
            )
        )
        grouped = (
            queryset.values("period", "transaction_type", "currency")
            .annotate(total=Sum("amount"))
            .order_by("period", "transaction_type")
        )
        return [
            {
                date_group: (
                    row["period"].date().isoformat()
                    if hasattr(row["period"], "date")
                    else row["period"].isoformat() if row["period"] else ""
                ),
                "transaction_type": row["transaction_type"],
                "currency": row["currency"],
                "amount": str(row["total"]),
            }
            for row in grouped[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "deposits":
        queryset = PaymentIntent.objects.filter(school=school)
        queryset = _date_range(queryset, "created_at", start_date, end_date)
        if filters.get("provider"):
            queryset = queryset.filter(provider=filters["provider"])
        if filters.get("status"):
            queryset = queryset.filter(status=filters["status"])
        if filters.get("parent"):
            queryset = queryset.filter(parent_id=filters["parent"])
        return [
            {
                "created_at": row.created_at.isoformat(),
                "reference": row.reference,
                "provider_reference": row.provider_reference,
                "parent_id": str(row.parent_id),
                "amount": str(row.amount),
                "currency": row.currency,
                "status": row.status,
            }
            for row in queryset.order_by("-created_at")[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "wallet-liabilities":
        wallets = Wallet.objects.filter(school=school).select_related("parent")
        if filters.get("parent"):
            wallets = wallets.filter(parent_id=filters["parent"])
        return [
            {
                "wallet_id": str(wallet.pk),
                "parent_id": str(wallet.parent_id),
                "currency": wallet.currency,
                "status": wallet.status,
                "balance": str(wallet.balance),
            }
            for wallet in wallets.order_by("parent_id")[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "invoice-payments":
        queryset = InvoicePaymentAllocation.objects.filter(
            school=school,
        ).select_related("invoice", "recorded_by")
        queryset = _date_range(queryset, "paid_at", start_date, end_date)
        queryset = queryset.filter(
            invoice__in=_scope_invoices(
                Invoice.objects.filter(school=school),
                filters,
                school,
            )
        )
        return [
            {
                "paid_at": row.paid_at.isoformat(),
                "invoice_number": row.invoice.invoice_number,
                "parent_id": str(row.invoice.parent_id),
                "student_id": str(row.invoice.student_id),
                "reference": row.reference,
                "payment_method": row.payment_method,
                "amount": str(row.amount),
                "currency": "NGN",
            }
            for row in queryset.order_by("-paid_at")[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "refunds":
        queryset = Refund.objects.filter(school=school).select_related(
            "invoice", "parent"
        )
        queryset = _date_range(queryset, "requested_at", start_date, end_date)
        if filters.get("status"):
            queryset = queryset.filter(status=filters["status"])
        if filters.get("parent"):
            queryset = queryset.filter(parent_id=filters["parent"])
        if filters.get("student"):
            queryset = queryset.filter(invoice__student_id=filters["student"])
        if filters.get("academic_session"):
            queryset = queryset.filter(
                invoice__academic_session_id=filters["academic_session"]
            )
        if filters.get("term"):
            queryset = queryset.filter(invoice__term_id=filters["term"])
        return [
            {
                "refund_reference": row.refund_reference,
                "requested_at": row.requested_at.isoformat(),
                "processed_at": (
                    row.processed_at.isoformat() if row.processed_at else ""
                ),
                "parent_id": str(row.parent_id),
                "invoice_id": str(row.invoice_id) if row.invoice_id else "",
                "amount": str(row.amount),
                "currency": row.currency,
                "status": row.status,
                "reason": row.reason,
            }
            for row in queryset.order_by("-requested_at")[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "outstanding-invoices":
        queryset = Invoice.objects.filter(
            school=school,
            balance_due__gt=0,
        ).exclude(status__in=[Invoice.Status.CANCELLED, Invoice.Status.DRAFT])
        queryset = _scope_invoices(queryset, filters, school)
        if filters.get("status"):
            queryset = queryset.filter(status=filters["status"])
        return [
            {
                "invoice_number": row.invoice_number,
                "parent_id": str(row.parent_id),
                "student_id": str(row.student_id),
                "academic_session_id": str(row.academic_session_id),
                "term_id": str(row.term_id),
                "total_amount": str(row.total_amount),
                "amount_paid": str(row.amount_paid),
                "balance_due": str(row.balance_due),
                "status": row.status,
                "due_date": row.due_date.isoformat(),
            }
            for row in queryset.order_by("due_date")[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "reconciliation":
        queryset = ReconciliationItem.objects.filter(
            school=school,
        ).select_related("reconciliation_run")
        if start_date:
            queryset = queryset.filter(reconciliation_run__end_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(reconciliation_run__start_date__lte=end_date)
        if filters.get("status"):
            queryset = queryset.filter(resolution_status=filters["status"])
        return [
            {
                "run_reference": row.reconciliation_run.run_reference,
                "provider_reference": row.provider_reference,
                "internal_reference": row.internal_reference,
                "provider_amount": str(row.provider_amount or ""),
                "internal_amount": str(row.internal_amount or ""),
                "currency": row.currency,
                "provider_status": row.provider_status,
                "internal_status": row.internal_status,
                "match_status": row.match_status,
                "resolution_status": row.resolution_status,
                "discrepancy_reason": row.discrepancy_reason,
            }
            for row in queryset.order_by("-created_at")[: MAX_REPORT_ROWS + 1]
        ]
    if report_type == "school-settlement":
        entries = LedgerEntry.objects.filter(
            account__school=school,
            account__kind=LedgerAccount.Kind.SCHOOL_SETTLEMENT_PAYABLE,
            journal__status=LedgerJournal.Status.POSTED,
        ).select_related("account", "journal")
        entries = _date_range(entries, "journal__posted_at", start_date, end_date)
        if filters.get("transaction_type"):
            entries = entries.filter(
                journal__transaction_type=filters["transaction_type"]
            )
        if filters.get("provider"):
            entries = entries.filter(journal__metadata__provider=filters["provider"])
        if filters.get("parent"):
            entries = entries.filter(journal__parent_id=filters["parent"])
        return [
            {
                "posted_at": entry.journal.posted_at.isoformat(),
                "journal_reference": entry.journal.reference,
                "account_code": entry.account.code,
                "side": entry.side,
                "amount": str(entry.amount),
                "currency": entry.account.currency,
            }
            for entry in entries.order_by("-journal__posted_at")[: MAX_REPORT_ROWS + 1]
        ]
    return []


def financial_report(*, school, report_type, filters):
    if report_type not in REPORT_TYPES:
        raise ValueError(f"Unknown financial report: {report_type}")
    rows = _report_rows(school=school, report_type=report_type, filters=filters)
    if len(rows) > MAX_REPORT_ROWS:
        raise ReportLimitExceeded(
            f"Reports are limited to {MAX_REPORT_ROWS} rows. Narrow the date range "
            "or filters and try again."
        )
    return rows


def _safe_csv_value(value):
    if not isinstance(value, str):
        return value
    if value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


def csv_export(*, school, report_type, filters, user):
    rows = financial_report(
        school=school,
        report_type=report_type,
        filters=filters,
    )
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=CSV_FIELDS[report_type])
    writer.writeheader()
    for row in rows:
        writer.writerow({key: _safe_csv_value(value) for key, value in row.items()})
    AuditLog.objects.create(
        school=school,
        user=user,
        action=AuditLog.Action.CREATE,
        entity_type="finance.export",
        entity_id=uuid.uuid4(),
        new_values={
            "report_type": report_type,
            "row_count": len(rows),
            "filters": {
                key: value.isoformat() if hasattr(value, "isoformat") else str(value)
                for key, value in filters.items()
                if value not in (None, "")
            },
        },
    )
    return output.getvalue(), len(rows)


def validate_filters(*, school, raw_filters):
    filters = {}
    if raw_filters.get("school") and str(school.pk) != raw_filters["school"]:
        raise LookupError("Requested school is outside the active tenant.")
    for key, model in (
        ("academic_session", AcademicSession),
        ("term", Term),
        ("parent", Parent),
        ("student", Student),
        ("fee_category", FeeCategory),
    ):
        value = raw_filters.get(key)
        if value:
            if not model.objects.filter(pk=value, school=school).exists():
                raise LookupError(f"Invalid {key} for the active school.")
            filters[key] = value
    for key in ("date_from", "date_to"):
        raw_value = raw_filters.get(key)
        if raw_value:
            parsed = parse_date(raw_value)
            if parsed is None:
                raise LookupError(f"{key} must use YYYY-MM-DD format.")
            filters[key] = parsed
    for key, allowed in (
        ("transaction_type", LedgerJournal.TransactionType.values),
        (
            "status",
            set(PaymentIntent.Status.values)
            | set(Refund.Status.values)
            | set(Invoice.Status.values)
            | set(ReconciliationItem.ResolutionStatus.values),
        ),
        ("provider", PaymentIntent.Provider.values),
    ):
        value = raw_filters.get(key)
        if value:
            if value not in allowed:
                raise LookupError(f"Invalid {key} filter.")
            filters[key] = value
    if (
        filters.get("date_from")
        and filters.get("date_to")
        and filters["date_to"] < filters["date_from"]
    ):
        raise LookupError("date_to must be on or after date_from.")
    return filters
