from datetime import timedelta

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import Http404, HttpResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.viewsets import ModelViewSet

from apps.academics.models import AcademicSession, Class, Term
from apps.accounts.models import SchoolMembership
from apps.accounts.tenancy import get_active_school
from apps.core.pagination import OptionalLimitOffsetPagination
from apps.core.permissions import IsFinancialStaff, IsSchoolMember
from apps.core.views import TenantScopedReadOnlyViewSet
from apps.fees.models import FeeStructure
from apps.invoices.models import Invoice, InvoiceItem
from apps.invoices.serializers import (
    BulkInvoiceCreateSerializer,
    InvoiceCreateSerializer,
    InvoiceDetailSerializer,
    InvoiceItemSerializer,
    InvoiceSerializer,
    InvoiceUpdateSerializer,
)
from apps.invoices.services import (
    cancel_invoice,
    generate_invoice,
    issue_invoice,
    update_draft_invoice,
)
from apps.parents.models import ParentStudentRelationship
from apps.payments.serializers import (
    InvoicePaymentAllocationSerializer,
    ParentPaymentAllocationSerializer,
    WalletInvoicePaymentSerializer,
    WalletInvoicePaySerializer,
)
from apps.payments.wallet_invoice_services import pay_invoice_from_wallet
from apps.schools.models import School
from apps.students.models import Student, StudentEnrollment
from apps.wallets.models import Wallet


class InvoiceViewSet(ModelViewSet):
    queryset = Invoice.objects.select_related(
        "school",
        "student",
        "parent",
        "academic_session",
        "term",
    )
    serializer_class = InvoiceSerializer
    pagination_class = OptionalLimitOffsetPagination
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = None

    def get_throttles(self):
        self.throttle_scope = "wallet_invoice_payment" if self.action == "pay" else None
        return super().get_throttles()

    def get_permissions(self):
        permission_classes = (
            [IsAuthenticated, IsFinancialStaff]
            if self.action
            in {
                "create",
                "update",
                "partial_update",
                "issue",
                "cancel",
                "bulk_generate",
            }
            else [IsAuthenticated, IsSchoolMember]
        )
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        if self.action == "create":
            return InvoiceCreateSerializer
        if self.action in {"update", "partial_update"}:
            return InvoiceUpdateSerializer
        if self.action == "retrieve":
            return InvoiceDetailSerializer
        return InvoiceSerializer

    def get_queryset(self):
        school = get_active_school(
            self.request,
            required=not self.request.user.is_superuser,
        )
        queryset = self.queryset
        roles = set()
        if school is not None:
            queryset = queryset.filter(school=school)
            roles = set(
                self.request.user.school_memberships.filter(
                    school=school,
                    is_active=True,
                ).values_list("role", flat=True)
            )
        elif not self.request.user.is_superuser:
            return queryset.none()
        if SchoolMembership.Role.PARENT in roles and not roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            queryset = queryset.filter(
                parent__user=self.request.user,
                student__parent_relationships__parent__user=self.request.user,
            )
        for field in ("student", "parent", "academic_session", "term", "status"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{field: value})
        if self.request.query_params.get("search"):
            search = self.request.query_params["search"].strip()
            queryset = queryset.filter(invoice_number__icontains=search)
        return queryset.distinct()

    def scope_queryset(self, queryset, roles):
        if self.request.user.is_superuser or roles & {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }:
            return queryset
        if SchoolMembership.Role.PARENT in roles:
            return queryset.filter(
                parent__user=self.request.user,
                student__parent_relationships__parent__user=self.request.user,
            )
        return queryset.none()

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        school = get_active_school(request)
        student = Student.objects.filter(pk=data["student_id"], school=school).first()
        session = AcademicSession.objects.filter(
            pk=data["academic_session_id"],
            school=school,
        ).first()
        term = Term.objects.filter(pk=data["term_id"], school=school).first()
        if student is None or session is None or term is None:
            raise Http404("Student or academic period not found in the active school.")
        if data.get("parent_id"):
            link = (
                ParentStudentRelationship.objects.filter(
                    school=school,
                    student=student,
                    parent_id=data["parent_id"],
                )
                .select_related("parent")
                .first()
            )
        else:
            link = (
                ParentStudentRelationship.objects.filter(
                    school=school,
                    student=student,
                )
                .select_related("parent")
                .order_by("-is_primary_contact", "created_at")
                .first()
            )
        if link is None:
            raise ValidationError(
                {"parent_id": "The student must have a linked parent or guardian."}
            )
        fee_structures = {
            str(structure.pk): structure
            for structure in FeeStructure.objects.filter(
                school=school,
                pk__in=[item["fee_structure_id"] for item in data["items"]],
            ).select_related("fee_category")
        }
        items = []
        for item in data["items"]:
            fee_structure = fee_structures.get(str(item["fee_structure_id"]))
            if fee_structure is None:
                raise Http404("Fee structure not found in the active school.")
            items.append(
                {
                    "fee_structure": fee_structure,
                    "quantity": item["quantity"],
                }
            )
        today = data.get("issue_date") or timezone.localdate()
        due_date = data.get("due_date") or (
            today + timedelta(days=school.settings.invoice_due_days)
        )
        invoice_number = data.get("invoice_number") or _next_invoice_number(school)
        try:
            invoice = generate_invoice(
                school=school,
                student=student,
                parent=link.parent,
                academic_session=session,
                term=term,
                invoice_number=invoice_number,
                issue_date=today,
                due_date=due_date,
                items=items,
                discount=data["discount"],
                issue=False,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            InvoiceSerializer(invoice).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        invoice = self.get_object()
        serializer = self.get_serializer(invoice, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            invoice = update_draft_invoice(
                invoice_id=invoice.pk,
                school=invoice.school,
                actor=request.user,
                **serializer.validated_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(InvoiceSerializer(invoice).data)

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Invoice records cannot be deleted.")

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        invoice = self.get_object()
        try:
            invoice = issue_invoice(
                invoice_id=invoice.pk,
                school=invoice.school,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(InvoiceSerializer(invoice).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        invoice = self.get_object()
        try:
            invoice = cancel_invoice(
                invoice_id=invoice.pk,
                school=invoice.school,
                actor=request.user,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(InvoiceSerializer(invoice).data)

    @action(detail=True, methods=["post"], url_path="pay")
    def pay(self, request, pk=None):
        invoice = self.get_object()
        roles = set(
            request.user.school_memberships.filter(
                school=invoice.school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        if SchoolMembership.Role.PARENT not in roles:
            raise PermissionDenied("Only the invoice's parent can pay by wallet.")
        serializer = WalletInvoicePaySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        wallet = Wallet.objects.filter(
            school=invoice.school,
            parent=invoice.parent,
            parent__user=request.user,
        ).first()
        if wallet is None:
            raise Http404("Wallet not found for this invoice in the active school.")
        try:
            payment = pay_invoice_from_wallet(
                wallet=wallet,
                invoice=invoice,
                amount=serializer.validated_data["amount"],
                idempotency_key=request.headers.get("Idempotency-Key", ""),
                initiated_by=request.user,
            )
        except DjangoPermissionDenied as exc:
            raise PermissionDenied(str(exc)) from exc
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            WalletInvoicePaymentSerializer(payment).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get"], url_path="balance")
    def balance(self, request, pk=None):
        invoice = self.get_object()
        self._require_invoice_financial_access(request, invoice)
        return Response(
            {
                "invoice_id": str(invoice.pk),
                "invoice_number": invoice.invoice_number,
                "currency": "NGN",
                "total_amount": invoice.total_amount,
                "amount_paid": invoice.amount_paid,
                "balance_due": invoice.balance_due,
                "status": invoice.status,
            }
        )

    @action(detail=True, methods=["get"], url_path="payments")
    def payments(self, request, pk=None):
        invoice = self.get_object()
        roles = self._require_invoice_financial_access(request, invoice)
        queryset = invoice.payment_allocations.select_related(
            "school",
            "invoice",
        ).order_by("-paid_at", "-created_at")
        serializer_class = (
            ParentPaymentAllocationSerializer
            if SchoolMembership.Role.PARENT in roles
            and not roles
            & {
                SchoolMembership.Role.SUPER_ADMIN,
                SchoolMembership.Role.SCHOOL_ADMIN,
                SchoolMembership.Role.SCHOOL_ACCOUNTANT,
            }
            else InvoicePaymentAllocationSerializer
        )
        return Response(serializer_class(queryset, many=True).data)

    @action(
        detail=True,
        methods=["get"],
        url_path=r"payments/(?P<allocation_id>[^/.]+)/receipt",
    )
    def payment_receipt(self, request, pk=None, allocation_id=None):
        invoice = self.get_object()
        self._require_invoice_financial_access(request, invoice)
        allocation = invoice.payment_allocations.filter(pk=allocation_id).first()
        if allocation is None:
            raise Http404("Payment receipt not found.")
        response = HttpResponse(
            _payment_receipt_pdf(invoice, allocation),
            content_type="application/pdf",
        )
        response["Content-Disposition"] = (
            f'attachment; filename="payment-{allocation.pk}-receipt.pdf"'
        )
        return response

    @staticmethod
    def _require_invoice_financial_access(request, invoice):
        roles = set(
            request.user.school_memberships.filter(
                school=invoice.school,
                is_active=True,
            ).values_list("role", flat=True)
        )
        finance_roles = {
            SchoolMembership.Role.SUPER_ADMIN,
            SchoolMembership.Role.SCHOOL_ADMIN,
            SchoolMembership.Role.SCHOOL_ACCOUNTANT,
        }
        if request.user.is_superuser:
            return finance_roles
        if (
            SchoolMembership.Role.PARENT in roles
            and invoice.parent.user_id == request.user.pk
        ) or roles & finance_roles:
            return roles
        raise Http404("Invoice not found in the active school.")

    @action(detail=True, methods=["get"], url_path="pdf")
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        buffer = _invoice_pdf(invoice)
        response = HttpResponse(buffer, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="{invoice.invoice_number}.pdf"'
        )
        return response

    @action(detail=False, methods=["get"])
    def overdue(self, request):
        queryset = (
            self.filter_queryset(self.get_queryset())
            .filter(
                due_date__lt=timezone.localdate(),
                balance_due__gt=0,
            )
            .exclude(status__in=[Invoice.Status.PAID, Invoice.Status.CANCELLED])
        )
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=False, methods=["get"])
    def outstanding(self, request):
        queryset = (
            self.filter_queryset(self.get_queryset())
            .filter(
                balance_due__gt=0,
            )
            .exclude(status__in=[Invoice.Status.PAID, Invoice.Status.CANCELLED])
        )
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=False, methods=["post"], url_path="bulk-generate")
    def bulk_generate(self, request):
        serializer = BulkInvoiceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        school = get_active_school(request)
        session = AcademicSession.objects.filter(
            pk=data["academic_session_id"], school=school
        ).first()
        term = Term.objects.filter(pk=data["term_id"], school=school).first()
        if session is None or term is None:
            raise Http404("Academic period not found in the active school.")
        fee_structures = list(
            FeeStructure.objects.filter(
                school=school,
                academic_session=session,
                term=term,
                is_active=True,
                pk__in=data["fee_structure_ids"],
            ).select_related("fee_category", "class_level")
        )
        if len(fee_structures) != len(set(data["fee_structure_ids"])):
            raise ValidationError(
                {"fee_structure_ids": "All selected fees must match this period."}
            )
        if data.get("student_ids"):
            students = Student.objects.filter(
                school=school,
                pk__in=data["student_ids"],
                status=Student.Status.ACTIVE,
            )
            if students.count() != len(set(data["student_ids"])):
                raise Http404("One or more students are not in the active school.")
        else:
            enrollment_scope = StudentEnrollment.objects.filter(
                school=school,
                academic_session=session,
                status=StudentEnrollment.Status.ENROLLED,
            )
            if data.get("class_id"):
                if not Class.objects.filter(
                    pk=data["class_id"],
                    school=school,
                ).exists():
                    raise Http404("Class not found in the active school.")
                enrollment_scope = enrollment_scope.filter(
                    class_level_id=data["class_id"]
                )
            students = Student.objects.filter(
                school=school,
                status=Student.Status.ACTIVE,
                enrollments__in=enrollment_scope,
            ).distinct()
        issue_date = data.get("issue_date") or timezone.localdate()
        due_date = data.get("due_date") or (
            issue_date + timedelta(days=school.settings.invoice_due_days)
        )
        created = []
        try:
            with transaction.atomic():
                for student in students.order_by("pk"):
                    enrollment = enrollment_scope_for_student(student, session, school)
                    applicable_fees = [
                        fee
                        for fee in fee_structures
                        if fee.class_level_id == enrollment.class_level_id
                        and fee.effective_from <= issue_date
                        and (
                            fee.effective_until is None
                            or fee.effective_until >= issue_date
                        )
                    ]
                    relationship = (
                        ParentStudentRelationship.objects.filter(
                            school=school,
                            student=student,
                        )
                        .select_related("parent")
                        .order_by("-is_primary_contact", "created_at")
                        .first()
                    )
                    if relationship is None:
                        raise ValidationError(
                            {
                                "student_id": (
                                    f"Student {student.admission_number} has no "
                                    "linked parent or guardian."
                                )
                            }
                        )
                    invoice = generate_invoice(
                        school=school,
                        student=student,
                        parent=relationship.parent,
                        academic_session=session,
                        term=term,
                        invoice_number=_next_invoice_number(school),
                        issue_date=issue_date,
                        due_date=due_date,
                        items=[
                            {"fee_structure": fee, "quantity": 1}
                            for fee in applicable_fees
                        ],
                        discount=data["discount"],
                        actor=request.user,
                        issue=True,
                    )
                    created.append(invoice)
        except DjangoValidationError as exc:
            raise ValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            ) from exc
        return Response(
            {
                "created_count": len(created),
                "invoices": InvoiceSerializer(created, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )


class InvoiceItemViewSet(TenantScopedReadOnlyViewSet):
    queryset = InvoiceItem.objects.select_related(
        "school",
        "invoice",
        "fee_category",
    )
    serializer_class = InvoiceItemSerializer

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


def _next_invoice_number(school):
    locked_school = School.objects.select_for_update().get(pk=school.pk)
    year = timezone.localdate().year
    prefix = f"{locked_school.settings.invoice_number_prefix}-{year}"
    sequence = (
        Invoice.objects.filter(
            school=locked_school,
            invoice_number__startswith=f"{prefix}-",
        ).count()
        + 1
    )
    invoice_number = f"{prefix}-{sequence:06d}"
    while Invoice.objects.filter(
        school=locked_school,
        invoice_number=invoice_number,
    ).exists():
        sequence += 1
        invoice_number = f"{prefix}-{sequence:06d}"
    return invoice_number


def enrollment_scope_for_student(student, academic_session, school):
    enrollment = (
        StudentEnrollment.objects.filter(
            school=school,
            student=student,
            academic_session=academic_session,
            status=StudentEnrollment.Status.ENROLLED,
        )
        .select_related("class_level")
        .first()
    )
    if enrollment is None:
        raise ValidationError(
            {"student_id": f"Student {student.admission_number} is not enrolled."}
        )
    return enrollment


def _invoice_pdf(invoice):
    invoice = (
        Invoice.objects.select_related(
            "school",
            "student",
            "parent__user",
            "academic_session",
            "term",
        )
        .prefetch_related("items__fee_category")
        .get(pk=invoice.pk)
    )
    lines = [
        invoice.school.name,
        f"Invoice: {invoice.invoice_number}",
        f"Student: {invoice.student.first_name} {invoice.student.last_name}",
        f"Admission: {invoice.student.admission_number}",
        f"Parent: {invoice.parent.user.get_full_name()} ({invoice.parent.user.email})",
        f"Period: {invoice.academic_session.name} / {invoice.term.name}",
        (
            f"Issued: {invoice.issue_date.isoformat()}    "
            f"Due: {invoice.due_date.isoformat()}"
        ),
        "",
        "Items:",
    ]
    for item in invoice.items.all():
        lines.append(
            f"{item.description}  {item.quantity} x {item.unit_amount:.2f}"
            f" = {item.total_amount:.2f}"
        )
    lines.extend(
        [
            "",
            f"Subtotal: {invoice.subtotal:.2f}",
            f"Discount: {invoice.discount:.2f}",
            f"Total: {invoice.total_amount:.2f}",
            f"Paid: {invoice.amount_paid:.2f}",
            f"Balance due: {invoice.balance_due:.2f}",
            f"Status: {invoice.status}",
        ]
    )
    return _pdf_document(lines)


def _payment_receipt_pdf(invoice, allocation):
    invoice = Invoice.objects.select_related("school", "student", "parent__user").get(
        pk=invoice.pk
    )
    lines = [
        invoice.school.name,
        "PAYMENT RECEIPT",
        f"Receipt reference: {allocation.reference or allocation.pk}",
        f"Invoice: {invoice.invoice_number}",
        f"Student: {invoice.student.first_name} {invoice.student.last_name}",
        f"Parent: {invoice.parent.user.get_full_name()}",
        f"Amount received: NGN {allocation.amount:.2f}",
        f"Payment method: {allocation.get_payment_method_display()}",
        f"Payment date: {allocation.paid_at.isoformat()}",
        f"Invoice balance: NGN {invoice.balance_due:.2f}",
        f"Invoice status: {invoice.status}",
    ]
    return _pdf_document(lines)


def _pdf_document(lines):
    commands = ["BT", "/F1 11 Tf", "50 790 Td"]
    for index, line in enumerate(lines):
        safe_line = (
            line.encode("ascii", "replace")
            .decode("ascii")
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )
        if index:
            commands.append("0 -15 Td")
        commands.append(f"({safe_line}) Tj")
    commands.append("ET")
    content = "\n".join(commands).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length "
        + str(len(content)).encode("ascii")
        + b" >>\nstream\n"
        + content
        + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)
