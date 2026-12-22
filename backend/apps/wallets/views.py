from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.utils.dateparse import parse_date
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.ledger.models import LedgerJournal
from apps.wallets.models import Wallet
from apps.wallets.serializers import WalletSerializer, WalletTransactionSerializer

FINANCE_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.SCHOOL_ACCOUNTANT,
}


class WalletViewSet(ReadOnlyModelViewSet):
    queryset = Wallet.objects.select_related("school", "parent")
    serializer_class = WalletSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = OptionalLimitOffsetPagination

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        queryset = self.queryset
        if school is not None:
            queryset = queryset.filter(school=school)
            roles = set(
                self.request.user.school_memberships.filter(
                    school=school,
                    is_active=True,
                ).values_list("role", flat=True)
            )
        elif self.request.user.is_superuser:
            roles = FINANCE_ROLES
        else:
            raise PermissionDenied("Select an active school.")

        if self.request.user.is_superuser or roles & FINANCE_ROLES:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(parent__user=self.request.user)
        raise PermissionDenied("Your school role cannot access wallets.")

    @action(detail=True, methods=["get"])
    def balance(self, request, pk=None):
        wallet = self.get_object()
        return Response(
            {
                "wallet_id": str(wallet.pk),
                "currency": wallet.currency,
                "balance": wallet.balance,
                "available_balance": wallet.available_balance,
            }
        )

    @action(detail=True, methods=["get"], url_path="transactions")
    def transactions(self, request, pk=None):
        wallet = self.get_object()
        account_id = wallet.ledger_account.pk
        queryset = (
            LedgerJournal.objects.filter(
                school=wallet.school,
                wallet=wallet,
                status=LedgerJournal.Status.POSTED,
                entries__account_id=account_id,
            )
            .prefetch_related("entries__account")
            .distinct()
        )
        search = request.query_params.get("search", "").strip()
        if len(search) > 100:
            raise ValidationError(
                {"search": "Search text must be 100 characters or fewer."}
            )
        if search:
            queryset = queryset.filter(
                Q(reference__icontains=search) | Q(description__icontains=search)
            )
        transaction_type = request.query_params.get("transaction_type", "")
        if transaction_type:
            if transaction_type not in LedgerJournal.TransactionType.values:
                raise ValidationError(
                    {"transaction_type": "Choose a valid transaction type."}
                )
            queryset = queryset.filter(transaction_type=transaction_type)
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        parsed_from = parse_date(date_from) if date_from else None
        parsed_to = parse_date(date_to) if date_to else None
        if date_from and parsed_from is None:
            raise ValidationError({"date_from": "Use YYYY-MM-DD format."})
        if date_to and parsed_to is None:
            raise ValidationError({"date_to": "Use YYYY-MM-DD format."})
        if parsed_from and parsed_to and parsed_from > parsed_to:
            raise ValidationError({"date_to": "Must be on or after date_from."})
        if parsed_from:
            queryset = queryset.filter(created_at__date__gte=parsed_from)
        if parsed_to:
            queryset = queryset.filter(created_at__date__lte=parsed_to)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = WalletTransactionSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(WalletTransactionSerializer(queryset, many=True).data)


class WalletTransactionDetailView(ReadOnlyModelViewSet):
    serializer_class = WalletTransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        school = get_active_school(self.request)
        roles = set(
            self.request.user.school_memberships.filter(
                school=school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        if roles & FINANCE_ROLES:
            wallets = Wallet.objects.filter(school=school)
        elif SchoolMembership.Role.PARENT in roles:
            wallets = Wallet.objects.filter(
                school=school,
                parent__user=self.request.user,
            )
        else:
            return LedgerJournal.objects.none()
        return LedgerJournal.objects.filter(
            wallet__in=wallets,
            status=LedgerJournal.Status.POSTED,
        ).prefetch_related("entries__account")
