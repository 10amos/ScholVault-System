from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsFinancialStaff
from apps.payments.models import ReconciliationItem, ReconciliationRun
from apps.payments.reconciliation_services import (
    resolve_reconciliation_item,
    run_reconciliation,
)
from apps.payments.serializers import (
    ReconciliationItemSerializer,
    ReconciliationResolutionSerializer,
    ReconciliationRunCreateSerializer,
    ReconciliationRunSerializer,
)


class ReconciliationViewSet(ModelViewSet):
    queryset = ReconciliationRun.objects.select_related("school", "initiated_by")
    serializer_class = ReconciliationRunSerializer
    pagination_class = OptionalLimitOffsetPagination
    permission_classes = [IsAuthenticated, IsFinancialStaff]

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        return (
            self.queryset.filter(school=school)
            if school is not None
            else self.queryset.none()
        )

    def create(self, request, *args, **kwargs):
        raise ValidationError(
            "Use the run action and provide a provider statement export."
        )

    def update(self, request, *args, **kwargs):
        raise ValidationError("Reconciliation runs are immutable.")

    def partial_update(self, request, *args, **kwargs):
        raise ValidationError("Reconciliation runs are immutable.")

    def destroy(self, request, *args, **kwargs):
        raise ValidationError("Reconciliation runs cannot be deleted.")

    @action(detail=False, methods=["post"])
    def run(self, request):
        serializer = ReconciliationRunCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request)
        try:
            reconciliation = run_reconciliation(
                school=school,
                initiated_by=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            ReconciliationRunSerializer(reconciliation).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"])
    def items(self, request, pk=None):
        reconciliation = self.get_object()
        queryset = reconciliation.items.select_related(
            "school",
            "reconciliation_run",
            "resolved_by",
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                ReconciliationItemSerializer(page, many=True).data
            )
        return Response(ReconciliationItemSerializer(queryset, many=True).data)


class ReconciliationItemResolveView(APIView):
    permission_classes = [IsAuthenticated, IsFinancialStaff]

    def post(self, request, item_id):
        school = get_active_school(request)
        item = ReconciliationItem.objects.filter(
            pk=item_id,
            school=school,
        ).first()
        if item is None:
            raise Http404("Reconciliation item not found.")
        serializer = ReconciliationResolutionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = resolve_reconciliation_item(
                item_id=item.pk,
                school=school,
                resolved_by=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(ReconciliationItemSerializer(item).data)
