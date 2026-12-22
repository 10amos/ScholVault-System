from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Prefetch, Sum
from django.http import Http404
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import get_active_school
from apps.collections.authorization_services import (
    AUTHORIZATION_TERMS,
    AUTHORIZATION_TERMS_VERSION,
    authorize_parent_payment_plan,
    withdraw_payment_authorization,
)
from apps.collections.models import (
    CollectionAttempt,
    FeeCollectionPolicy,
    ParentPaymentPlan,
    PaymentAuthorization,
    PaymentInstalment,
)
from apps.collections.serializers import (
    CollectionAttemptSerializer,
    FeeCollectionPolicySerializer,
    ParentPaymentPlanCreateSerializer,
    ParentPaymentPlanSerializer,
    PaymentAuthorizationSerializer,
    PaymentPlanAuthorizationRequestSerializer,
)
from apps.collections.services import (
    create_fee_collection_policy,
    create_parent_payment_plan,
    pause_fee_collection_policy,
    resume_fee_collection_policy,
    update_fee_collection_policy,
)
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsFinancialStaff
from apps.invoices.models import Invoice
from apps.ledger.services import get_wallet_balance
from apps.schools.models import SchoolSettings
from apps.wallets.models import Wallet

STAFF_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.SCHOOL_ACCOUNTANT,
}
ZERO = Decimal("0.00")


def _active_roles(request, school):
    return set(
        request.user.school_memberships.filter(
            school=school,
            is_active=True,
        ).values_list("role", flat=True)
    )


def _school_currency(school):
    return (
        SchoolSettings.objects.filter(school=school)
        .values_list("currency", flat=True)
        .first()
        or "NGN"
    )


class FeeCollectionPolicyViewSet(ModelViewSet):
    queryset = FeeCollectionPolicy.objects.select_related(
        "school",
        "academic_session",
        "term",
        "fee_category",
        "created_by",
    ).prefetch_related("applicable_classes")
    serializer_class = FeeCollectionPolicySerializer
    pagination_class = OptionalLimitOffsetPagination
    permission_classes = [IsAuthenticated, IsFinancialStaff]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsFinancialStaff()]

    def get_queryset(self):
        school = get_active_school(self.request)
        roles = _active_roles(self.request, school)
        queryset = self.queryset.filter(school=school)
        if roles & STAFF_ROLES:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(status=FeeCollectionPolicy.Status.ACTIVE)
        return queryset.none()

    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        school = get_active_school(request)
        policies = FeeCollectionPolicy.objects.filter(school=school)
        plans = ParentPaymentPlan.objects.filter(school=school)
        attempts = CollectionAttempt.objects.filter(school=school).select_related(
            "parent__user",
            "student",
            "invoice",
            "instalment",
            "wallet_payment",
        )
        overdue_invoices = Invoice.objects.filter(
            school=school,
            status=Invoice.Status.OVERDUE,
        )

        policy_counts = {
            row["status"]: row["count"]
            for row in policies.values("status").annotate(count=Count("id"))
        }
        plan_counts = {
            row["status"]: row["count"]
            for row in plans.values("status").annotate(count=Count("id"))
        }
        plan_totals = plans.aggregate(
            total_scheduled=Sum("total_amount"),
            total_collected=Sum("amount_paid"),
            total_outstanding=Sum("outstanding_amount"),
        )
        attempt_counts = {
            row["status"]: row["count"]
            for row in attempts.values("status").annotate(count=Count("id"))
        }
        successful_amount = (
            attempts.filter(status=CollectionAttempt.Status.SUCCESSFUL).aggregate(
                total=Sum("wallet_payment__amount")
            )["total"]
            or ZERO
        )
        failed_by_reason = list(
            attempts.filter(status=CollectionAttempt.Status.FAILED)
            .values("failure_reason")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
        overdue_totals = overdue_invoices.aggregate(
            count=Count("id"),
            amount=Sum("balance_due"),
        )

        return Response(
            {
                "school_id": str(school.pk),
                "currency": _school_currency(school),
                "policies": {
                    "total": sum(policy_counts.values()),
                    "active": policy_counts.get(FeeCollectionPolicy.Status.ACTIVE, 0),
                    "paused": policy_counts.get(FeeCollectionPolicy.Status.PAUSED, 0),
                    "draft": policy_counts.get(FeeCollectionPolicy.Status.DRAFT, 0),
                    "cancelled": policy_counts.get(
                        FeeCollectionPolicy.Status.CANCELLED, 0
                    ),
                },
                "plans": {
                    "total": sum(plan_counts.values()),
                    "active": plan_counts.get(ParentPaymentPlan.Status.ACTIVE, 0),
                    "pending": plan_counts.get(ParentPaymentPlan.Status.PENDING, 0),
                    "paused": plan_counts.get(ParentPaymentPlan.Status.PAUSED, 0),
                    "completed": plan_counts.get(
                        ParentPaymentPlan.Status.COMPLETED, 0
                    ),
                    "defaulted": plan_counts.get(
                        ParentPaymentPlan.Status.DEFAULTED, 0
                    ),
                    "cancelled": plan_counts.get(
                        ParentPaymentPlan.Status.CANCELLED, 0
                    ),
                    "total_scheduled_amount": str(
                        plan_totals["total_scheduled"] or ZERO
                    ),
                    "total_collected_amount": str(
                        plan_totals["total_collected"] or ZERO
                    ),
                    "total_outstanding_amount": str(
                        plan_totals["total_outstanding"] or ZERO
                    ),
                },
                "attempts": {
                    "total": sum(attempt_counts.values()),
                    "successful": attempt_counts.get(
                        CollectionAttempt.Status.SUCCESSFUL, 0
                    ),
                    "failed": attempt_counts.get(CollectionAttempt.Status.FAILED, 0),
                    "pending": attempt_counts.get(CollectionAttempt.Status.PENDING, 0),
                    "processing": attempt_counts.get(
                        CollectionAttempt.Status.PROCESSING, 0
                    ),
                    "successful_amount": str(successful_amount),
                    "failed_by_reason": failed_by_reason,
                },
                "invoices": {
                    "overdue_count": overdue_totals["count"] or 0,
                    "overdue_amount": str(overdue_totals["amount"] or ZERO),
                },
                "recent_attempts": CollectionAttemptSerializer(
                    attempts.order_by("-created_at")[:10],
                    many=True,
                ).data,
            }
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        classes = values.pop("applicable_classes", [])
        requested_status = values.pop("status", FeeCollectionPolicy.Status.DRAFT)
        if requested_status != FeeCollectionPolicy.Status.DRAFT:
            raise ValidationError({"status": "New policies must start as DRAFT."})
        try:
            policy = create_fee_collection_policy(
                school=get_active_school(request),
                actor=request.user,
                applicable_classes=classes,
                **values,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            self.get_serializer(policy).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        if not kwargs.get("partial", False):
            raise ValidationError("Use PATCH to modify a collection policy.")
        return self.partial_update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        current = self.get_object()
        serializer = self.get_serializer(current, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            policy = update_fee_collection_policy(
                policy_id=current.pk,
                school=get_active_school(request),
                actor=request.user,
                values=dict(serializer.validated_data),
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(self.get_serializer(policy).data)

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Collection policies are retained; cancel them instead.")

    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        return self._change_status(request, pk, pause_fee_collection_policy)

    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        return self._change_status(request, pk, resume_fee_collection_policy)

    def _change_status(self, request, pk, service):
        policy = self.get_queryset().filter(pk=pk).first()
        if policy is None:
            raise Http404("Collection policy not found.")
        try:
            policy = service(
                policy_id=policy.pk,
                school=get_active_school(request),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(self.get_serializer(policy).data)


class ParentPaymentPlanViewSet(ModelViewSet):
    queryset = ParentPaymentPlan.objects.select_related(
        "school",
        "parent__user",
        "student",
        "invoice",
        "collection_policy",
    ).prefetch_related(
        "instalments",
        Prefetch(
            "authorizations",
            queryset=PaymentAuthorization.objects.order_by("-authorization_date"),
        ),
    )
    serializer_class = ParentPaymentPlanSerializer
    pagination_class = OptionalLimitOffsetPagination
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        school = get_active_school(self.request)
        roles = _active_roles(self.request, school)
        queryset = self.queryset.filter(school=school)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if roles & STAFF_ROLES:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(parent__user=self.request.user)
        return queryset.none()

    @action(detail=False, methods=["get"])
    def dashboard(self, request):
        school = get_active_school(request)
        plans = self.get_queryset()
        plan_counts = {
            row["status"]: row["count"]
            for row in plans.values("status").annotate(count=Count("id"))
        }
        plan_totals = plans.aggregate(
            total_scheduled=Sum("total_amount"),
            total_paid=Sum("amount_paid"),
            total_outstanding=Sum("outstanding_amount"),
        )
        wallet = (
            Wallet.objects.filter(school=school, parent__user=request.user)
            .order_by("created_at")
            .first()
        )
        wallet_data = None
        if wallet is not None:
            wallet_data = {
                "id": str(wallet.pk),
                "currency": wallet.currency,
                "status": wallet.status,
                "available_balance": str(get_wallet_balance(wallet)),
            }

        upcoming_instalments_qs = (
            PaymentInstalment.objects.filter(
                payment_plan__in=plans,
                payment_plan__status__in=[
                    ParentPaymentPlan.Status.ACTIVE,
                    ParentPaymentPlan.Status.PENDING,
                ],
                status__in=[
                    PaymentInstalment.Status.PENDING,
                    PaymentInstalment.Status.OVERDUE,
                    PaymentInstalment.Status.PARTIALLY_PAID,
                ],
            )
            .select_related(
                "payment_plan__invoice",
                "payment_plan__student",
            )
            .order_by("due_date", "instalment_number")
        )
        upcoming_instalments = [
            {
                "id": str(item.pk),
                "payment_plan_id": str(item.payment_plan_id),
                "invoice_id": str(item.payment_plan.invoice_id),
                "invoice_number": item.payment_plan.invoice.invoice_number,
                "student_name": (
                    f"{item.payment_plan.student.first_name} "
                    f"{item.payment_plan.student.last_name}".strip()
                ),
                "instalment_number": item.instalment_number,
                "due_date": item.due_date.isoformat(),
                "amount_due": str(item.amount_due),
                "amount_paid": str(item.amount_paid),
                "remaining_amount": str(item.amount_due - item.amount_paid),
                "currency": item.payment_plan.currency,
                "status": item.status,
                "plan_status": item.payment_plan.status,
            }
            for item in upcoming_instalments_qs[:5]
        ]

        attempts = (
            CollectionAttempt.objects.filter(
                school=school,
                payment_plan__in=plans,
            )
            .select_related(
                "parent__user",
                "student",
                "invoice",
                "instalment",
                "wallet_payment",
            )
            .order_by("-created_at")
        )

        return Response(
            {
                "school_id": str(school.pk),
                "currency": _school_currency(school),
                "wallet": wallet_data,
                "plans": {
                    "total": sum(plan_counts.values()),
                    "active": plan_counts.get(ParentPaymentPlan.Status.ACTIVE, 0),
                    "pending": plan_counts.get(ParentPaymentPlan.Status.PENDING, 0),
                    "paused": plan_counts.get(ParentPaymentPlan.Status.PAUSED, 0),
                    "completed": plan_counts.get(
                        ParentPaymentPlan.Status.COMPLETED, 0
                    ),
                    "defaulted": plan_counts.get(
                        ParentPaymentPlan.Status.DEFAULTED, 0
                    ),
                    "total_scheduled_amount": str(
                        plan_totals["total_scheduled"] or ZERO
                    ),
                    "total_paid_amount": str(plan_totals["total_paid"] or ZERO),
                    "total_outstanding_amount": str(
                        plan_totals["total_outstanding"] or ZERO
                    ),
                },
                "next_collection": (
                    upcoming_instalments[0] if upcoming_instalments else None
                ),
                "upcoming_instalments": upcoming_instalments,
                "recent_attempts": CollectionAttemptSerializer(
                    attempts[:10],
                    many=True,
                ).data,
            }
        )

    def create(self, request, *args, **kwargs):
        school = get_active_school(request)
        if not request.user.school_memberships.filter(
            school=school,
            is_active=True,
            role=SchoolMembership.Role.PARENT,
        ).exists():
            raise ValidationError("Only a parent can create a payment plan.")
        serializer = ParentPaymentPlanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        custom_schedule = values.pop("instalments", [])
        try:
            plan = create_parent_payment_plan(
                school=school,
                actor=request.user,
                custom_schedule=custom_schedule,
                **values,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            ParentPaymentPlanSerializer(plan).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="authorization-terms")
    def authorization_terms(self, request, pk=None):
        plan = self.get_object()
        return Response(
            {
                "terms_version": AUTHORIZATION_TERMS_VERSION,
                "terms": AUTHORIZATION_TERMS,
                "payment_plan_id": str(plan.pk),
                "invoice_id": str(plan.invoice_id),
                "invoice_number": plan.invoice.invoice_number,
                "authorized_amount": str(plan.outstanding_amount),
                "currency": plan.currency,
                "frequency": plan.frequency,
                "instalments": [
                    {
                        "number": item.instalment_number,
                        "due_date": item.due_date,
                        "amount_due": str(item.amount_due),
                    }
                    for item in plan.instalments.all()
                ],
            }
        )

    @action(detail=True, methods=["post"])
    def authorize(self, request, pk=None):
        plan = self.get_object()
        serializer = PaymentPlanAuthorizationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            authorization = authorize_parent_payment_plan(
                payment_plan_id=plan.pk,
                school=get_active_school(request),
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            PaymentAuthorizationSerializer(authorization).data,
            status=status.HTTP_201_CREATED,
        )


class PaymentAuthorizationViewSet(ModelViewSet):
    queryset = PaymentAuthorization.objects.select_related(
        "school",
        "parent__user",
        "wallet",
        "payment_plan__student",
        "payment_plan__invoice",
    )
    serializer_class = PaymentAuthorizationSerializer
    pagination_class = OptionalLimitOffsetPagination
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        school = get_active_school(self.request)
        roles = _active_roles(self.request, school)
        queryset = self.queryset.filter(school=school)
        if roles & STAFF_ROLES:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(parent__user=self.request.user)
        return queryset.none()

    def create(self, request, *args, **kwargs):
        raise ValidationError(
            "Authorize a payment plan using its explicit authorization action."
        )

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        authorization = self.get_object()
        try:
            authorization = withdraw_payment_authorization(
                authorization_id=authorization.pk,
                school=get_active_school(request),
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(self.get_serializer(authorization).data)


class CollectionAttemptViewSet(ReadOnlyModelViewSet):
    queryset = CollectionAttempt.objects.select_related(
        "school",
        "parent__user",
        "student",
        "invoice",
        "wallet",
        "payment_plan",
        "instalment",
        "wallet_payment",
    )
    serializer_class = CollectionAttemptSerializer
    pagination_class = OptionalLimitOffsetPagination
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        school = get_active_school(self.request)
        roles = _active_roles(self.request, school)
        queryset = self.queryset.filter(school=school)
        if roles & STAFF_ROLES:
            scoped = queryset
        elif SchoolMembership.Role.PARENT in roles:
            scoped = queryset.filter(parent__user=self.request.user)
        else:
            return queryset.none()

        params = self.request.query_params
        if params.get("status"):
            scoped = scoped.filter(status=params["status"])
        if params.get("failure_reason"):
            scoped = scoped.filter(failure_reason=params["failure_reason"])
        if params.get("payment_plan"):
            scoped = scoped.filter(payment_plan_id=params["payment_plan"])
        if params.get("invoice"):
            scoped = scoped.filter(invoice_id=params["invoice"])
        if params.get("date_from"):
            scoped = scoped.filter(created_at__date__gte=params["date_from"])
        if params.get("date_to"):
            scoped = scoped.filter(created_at__date__lte=params["date_to"])
        return scoped
