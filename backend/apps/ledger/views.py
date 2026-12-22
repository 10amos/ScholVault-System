from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.tenancy import get_active_school
from apps.core.permissions import IsFinancialStaff, IsSchoolAdministrator
from apps.ledger.models import LedgerAccount, LedgerJournal
from apps.ledger.services import (
    post_financial_adjustment,
    reverse_journal_idempotently,
)


class JournalReversalSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class FinancialAdjustmentSerializer(serializers.Serializer):
    debit_account_id = serializers.UUIDField()
    credit_account_id = serializers.UUIDField()
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    reason = serializers.CharField(max_length=200)


class JournalReversalView(APIView):
    permission_classes = [IsAuthenticated, IsFinancialStaff]

    def post(self, request, journal_id):
        school = get_active_school(request)
        original = LedgerJournal.objects.filter(
            pk=journal_id,
            school=school,
            status=LedgerJournal.Status.POSTED,
        ).first()
        if original is None:
            raise Http404("Posted journal not found.")
        serializer = JournalReversalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            reversal = reverse_journal_idempotently(
                journal_id=original.pk,
                school=school,
                idempotency_key=request.headers.get("Idempotency-Key", ""),
                reason=serializer.validated_data["reason"],
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            {
                "id": str(reversal.pk),
                "reference": reversal.reference,
                "reversal_of": str(original.pk),
                "transaction_type": reversal.transaction_type,
                "amount": str(reversal.amount),
                "currency": reversal.currency,
                "status": reversal.status,
                "posted_at": reversal.posted_at,
            }
        )


class FinancialAdjustmentView(APIView):
    permission_classes = [IsAuthenticated, IsSchoolAdministrator]

    def get(self, request):
        school = get_active_school(request)
        accounts = LedgerAccount.objects.filter(
            school=school,
            wallet__isnull=True,
        ).order_by("code")
        return Response(
            [
                {
                    "id": str(account.pk),
                    "code": account.code,
                    "name": account.name,
                    "kind": account.kind,
                    "currency": account.currency,
                }
                for account in accounts
            ]
        )

    def post(self, request):
        school = get_active_school(request)
        serializer = FinancialAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            journal = post_financial_adjustment(
                school=school,
                actor=request.user,
                idempotency_key=request.headers.get("Idempotency-Key", ""),
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            {
                "id": str(journal.pk),
                "reference": journal.reference,
                "transaction_type": journal.transaction_type,
                "amount": str(journal.amount),
                "currency": journal.currency,
                "status": journal.status,
                "posted_at": journal.posted_at,
            }
        )
