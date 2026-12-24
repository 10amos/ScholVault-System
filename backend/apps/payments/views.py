import hashlib
import json

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsFinancialStaff, IsSchoolMember
from apps.invoices.models import Invoice
from apps.payments.gateway_services import (
    PaymentInitializationInProgress,
    initialize_wallet_deposit,
    verify_and_process_deposit,
)
from apps.payments.gateways import flutterwave, paystack
from apps.payments.gateways.paystack import PaymentProviderError
from apps.payments.models import (
    InvoicePaymentAllocation,
    PaymentIntent,
    PaymentWebhookEvent,
    Refund,
    WalletInvoicePayment,
)
from apps.payments.refund_services import (
    approve_refund,
    process_invoice_refund,
    reject_refund,
    request_invoice_refund,
)
from apps.payments.serializers import (
    InvoicePaymentAllocationSerializer,
    ParentPaymentAllocationSerializer,
    PaymentAllocationCreateSerializer,
    PaymentIntentSerializer,
    RefundCreateSerializer,
    RefundRejectSerializer,
    RefundSerializer,
    WalletDepositInitializeSerializer,
)
from apps.payments.services import allocate_invoice_payment
from apps.wallets.models import Wallet


class PaymentInitializationConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Payment initialization with this key is already in progress."


class PaymentGatewayUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "Payment provider is temporarily unavailable."


class InvoicePaymentAllocationViewSet(ModelViewSet):
    queryset = InvoicePaymentAllocation.objects.select_related(
        "school",
        "invoice",
    )
    serializer_class = InvoicePaymentAllocationSerializer
    pagination_class = OptionalLimitOffsetPagination

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsFinancialStaff]
            if self.action == "create"
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == "create":
            return PaymentAllocationCreateSerializer
        if self.request.user.is_superuser:
            return InvoicePaymentAllocationSerializer
        school = get_active_school(self.request, required=False)
        roles = (
            set(
                self.request.user.school_memberships.filter(
                    school=school,
                    is_active=True,
                ).values_list("role", flat=True)
            )
            if school
            else set()
        )
        if SchoolMembership.Role.PARENT in roles and not roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            return ParentPaymentAllocationSerializer
        return InvoicePaymentAllocationSerializer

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
        else:
            roles = set()
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(
                invoice__parent__user=self.request.user,
                invoice__student__parent_relationships__parent__user=self.request.user,
            )
        return queryset.none()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        school = get_active_school(request)
        try:
            allocation = allocate_invoice_payment(
                invoice_id=data["invoice_id"],
                school=school,
                amount=data["amount"],
                reference=data.get("reference", ""),
                notes=data.get("notes", ""),
                payment_method=data["payment_method"],
                paid_at=data.get("paid_at"),
                actor=request.user,
            )
        except Invoice.DoesNotExist as exc:
            raise Http404("Invoice not found in the active school.") from exc
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            InvoicePaymentAllocationSerializer(allocation).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        raise PermissionDenied("Payment records are immutable.")

    def partial_update(self, request, *args, **kwargs):
        raise PermissionDenied("Payment records are immutable.")

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Payment records are immutable.")

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(invoice__parent__user=self.request.user)
        return queryset.none()


class PaymentInitializeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_initialize"

    def post(self, request):
        school = get_active_school(request)
        roles = set(
            request.user.school_memberships.filter(
                school=school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        if SchoolMembership.Role.PARENT not in roles:
            raise PermissionDenied("Only parents can initialize wallet deposits.")
        serializer = WalletDepositInitializeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wallet = Wallet.objects.filter(
            pk=serializer.validated_data["wallet_id"],
            school=school,
            parent__user=request.user,
        ).first()
        if wallet is None:
            raise Http404("Wallet not found in the active school.")
        idempotency_key = request.headers.get("Idempotency-Key", "")
        try:
            intent = initialize_wallet_deposit(
                wallet=wallet,
                amount=serializer.validated_data["amount"],
                idempotency_key=idempotency_key,
            )
        except PaymentInitializationInProgress as exc:
            raise PaymentInitializationConflict(str(exc)) from exc
        except PaymentProviderError as exc:
            raise PaymentGatewayUnavailable(str(exc)) from exc
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(PaymentIntentSerializer(intent).data, status=status.HTTP_200_OK)


class PaymentStatusView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_status"

    def get(self, request, reference):
        school = get_active_school(request)
        intent = PaymentIntent.objects.filter(
            school=school,
            reference=reference,
        ).select_related("parent", "wallet")
        intent = intent.first()
        if intent is None:
            raise Http404("Payment reference not found in the active school.")
        roles = set(
            request.user.school_memberships.filter(
                school=school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        if (
            intent.parent.user_id != request.user.pk
            and not request.user.is_superuser
            and not roles
            & {
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
                SchoolMembership.Role.SCHOOL_ACCOUNTANT,
            }
        ):
            raise Http404("Payment reference not found in the active school.")
        try:
            intent = verify_and_process_deposit(
                reference,
                transaction_id=request.query_params.get("transaction_id"),
            )
        except PaymentProviderError as exc:
            raise PaymentGatewayUnavailable(str(exc)) from exc
        except (DjangoValidationError, PaymentIntent.DoesNotExist) as exc:
            detail = (
                exc.message_dict
                if hasattr(exc, "message_dict")
                else (
                    exc.messages
                    if hasattr(exc, "messages")
                    else "Payment reference could not be verified."
                )
            )
            raise ValidationError(detail) from exc
        return Response(PaymentIntentSerializer(intent).data)


class PaymentWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @staticmethod
    def _safe_payload(event_type, data, reference):
        return {
            "event": event_type[:80],
            "reference": reference[:100],
            "data": {
                key: data.get(key)
                for key in ("status", "amount", "currency", "id")
                if data.get(key) is not None
            },
        }

    def post(self, request, provider):
        provider_code = provider.upper()
        gateways = {
            PaymentIntent.Provider.PAYSTACK: paystack,
            PaymentIntent.Provider.FLUTTERWAVE: flutterwave,
        }
        gateway = gateways.get(provider_code)
        if gateway is None:
            raise Http404("Unsupported payment provider.")
        raw_body = request.body
        event_key = hashlib.sha256(raw_body).hexdigest()
        signature_header = (
            "verif-hash"
            if provider_code == PaymentIntent.Provider.FLUTTERWAVE
            else "x-paystack-signature"
        )
        signature = request.headers.get(signature_header, "")
        if not gateway.verify_webhook_signature(raw_body, signature):
            PaymentWebhookEvent.objects.get_or_create(
                event_key=event_key,
                defaults={
                    "provider": provider_code,
                    "signature_valid": False,
                    "status": PaymentWebhookEvent.Status.REJECTED,
                    "error": "Invalid webhook signature.",
                },
            )
            return Response(
                {"detail": "Invalid webhook signature."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            payload = json.loads(raw_body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            PaymentWebhookEvent.objects.get_or_create(
                event_key=event_key,
                defaults={
                    "provider": provider_code,
                    "signature_valid": True,
                    "status": PaymentWebhookEvent.Status.REJECTED,
                    "error": "Signed webhook body was not valid JSON.",
                },
            )
            return Response(
                {"detail": "Invalid webhook JSON."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = payload.get("data") if isinstance(payload, dict) else None
        data = data if isinstance(data, dict) else {}
        event_type = payload.get("event", "") if isinstance(payload, dict) else ""
        event_type = event_type if isinstance(event_type, str) else ""
        reference = data.get(
            "tx_ref"
            if provider_code == PaymentIntent.Provider.FLUTTERWAVE
            else "reference",
            "",
        )
        reference = reference if isinstance(reference, str) else ""
        event, created = PaymentWebhookEvent.objects.get_or_create(
            event_key=event_key,
            defaults={
                "provider": provider_code,
                "event_type": str(event_type)[:80],
                "reference": reference[:100],
                "signature_valid": True,
                "payload": self._safe_payload(
                    str(event_type),
                    data,
                    reference,
                ),
            },
        )
        if not event.signature_valid:
            event.event_type = str(event_type)[:80]
            event.reference = reference[:100]
            event.signature_valid = True
            event.status = PaymentWebhookEvent.Status.RECEIVED
            event.error = ""
            event.payload = self._safe_payload(
                str(event_type),
                data,
                reference,
            )
            event.save(
                update_fields=[
                    "event_type",
                    "reference",
                    "signature_valid",
                    "status",
                    "error",
                    "payload",
                ],
            )
        if event.status == PaymentWebhookEvent.Status.PROCESSED:
            return Response({"status": "processed", "duplicate": True})

        supported_events = (
            {"charge.completed"}
            if provider_code == PaymentIntent.Provider.FLUTTERWAVE
            else {"charge.success", "charge.failed", "charge.abandoned"}
        )
        if event_type not in supported_events:
            event.status = PaymentWebhookEvent.Status.PROCESSED
            event.processed_at = timezone.now()
            event.save(update_fields=["status", "processed_at"])
            return Response({"status": "ignored"})
        if not reference:
            event.status = PaymentWebhookEvent.Status.REJECTED
            event.error = "Webhook did not contain a payment reference."
            event.save(update_fields=["status", "error"])
            return Response(
                {"detail": event.error},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            verify_and_process_deposit(
                reference,
                transaction_id=data.get("id")
                if provider_code == PaymentIntent.Provider.FLUTTERWAVE
                else None,
                provider_code=provider_code,
            )
        except PaymentProviderError:
            return Response(
                {"detail": "Provider verification is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except PaymentIntent.DoesNotExist:
            event.status = PaymentWebhookEvent.Status.REJECTED
            event.error = "No matching ScholVault payment intent."
            event.save(update_fields=["status", "error"])
            return Response({"detail": event.error}, status=status.HTTP_404_NOT_FOUND)
        except DjangoValidationError as exc:
            event.status = PaymentWebhookEvent.Status.REJECTED
            event.error = str(exc)[:255]
            event.save(update_fields=["status", "error"])
            return Response(
                {"detail": "Verified provider data did not match the payment intent."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        event.status = PaymentWebhookEvent.Status.PROCESSED
        event.processed_at = timezone.now()
        event.save(update_fields=["status", "processed_at"])
        return Response({"status": "processed", "duplicate": not created})


class RefundViewSet(ModelViewSet):
    queryset = Refund.objects.select_related(
        "school",
        "parent",
        "wallet",
        "original_payment",
        "payment_intent",
        "invoice",
        "journal",
        "requested_by",
        "approved_by",
    )
    serializer_class = RefundSerializer
    pagination_class = OptionalLimitOffsetPagination
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = None

    def get_throttles(self):
        self.throttle_scope = "refund_request" if self.action == "create" else None
        return super().get_throttles()

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsFinancialStaff]
            if self.action in {"approve", "reject", "process"}
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        if school is None:
            return self.queryset.none()
        queryset = self.queryset.filter(school=school)
        roles = set(
            self.request.user.school_memberships.filter(
                school=school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        finance_roles = {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }
        if self.request.user.is_superuser or roles & finance_roles:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(parent__user=self.request.user)
        return queryset.none()

    def create(self, request, *args, **kwargs):
        serializer = RefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = get_active_school(request)
        original_payment = (
            WalletInvoicePayment.objects.filter(
                pk=serializer.validated_data["original_payment_id"],
                school=school,
                parent__user=request.user,
            )
            .select_related("school", "parent", "wallet", "invoice")
            .first()
        )
        if original_payment is None:
            raise Http404("Eligible invoice payment not found.")
        try:
            refund = request_invoice_refund(
                original_payment=original_payment,
                amount=serializer.validated_data["amount"],
                reason=serializer.validated_data["reason"],
                idempotency_key=request.headers.get("Idempotency-Key", ""),
                requested_by=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(RefundSerializer(refund).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        raise PermissionDenied("Refund records are immutable outside their workflow.")

    def partial_update(self, request, *args, **kwargs):
        raise PermissionDenied("Refund records are immutable outside their workflow.")

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Refund records cannot be deleted.")

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        refund = self.get_object()
        try:
            refund = approve_refund(
                refund_id=refund.pk,
                school=refund.school,
                approved_by=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(RefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        refund = self.get_object()
        serializer = RefundRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            refund = reject_refund(
                refund_id=refund.pk,
                school=refund.school,
                rejected_by=request.user,
                reason=serializer.validated_data["reason"],
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(RefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        refund = self.get_object()
        try:
            refund = process_invoice_refund(
                refund_id=refund.pk,
                school=refund.school,
                processed_by=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(RefundSerializer(refund).data)
