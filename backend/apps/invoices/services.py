from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.accounts.models import SchoolMembership
from apps.audit.models import AuditLog
from apps.audit.services import record_audit_log
from apps.invoices.models import Invoice, InvoiceItem
from apps.parents.models import ParentStudentRelationship
from apps.students.models import StudentEnrollment

CENT = Decimal("0.01")
PAYMENT_ROLES = {
    SchoolMembership.Role.SUPER_ADMIN,
    SchoolMembership.Role.SCHOOL_ADMIN,
    SchoolMembership.Role.SCHOOL_ACCOUNTANT,
}


def _money(value):
    if isinstance(value, float):
        raise TypeError("Financial values must not use floating-point numbers.")
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _authorize(actor, school):
    if actor is not None and not actor.is_superuser:
        if not actor.school_memberships.filter(
            school=school,
            is_active=True,
            role__in=PAYMENT_ROLES,
        ).exists():
            raise PermissionDenied("You cannot manage invoices in this school.")


@transaction.atomic
def generate_invoice(
    *,
    school,
    student,
    parent,
    academic_session,
    term,
    invoice_number,
    issue_date,
    due_date,
    items,
    discount=Decimal("0.00"),
    issue=True,
    actor=None,
):
    student = type(student).objects.select_for_update().get(pk=student.pk)
    if student.school_id != school.pk or parent.school_id != school.pk:
        raise ValidationError("Invoice parties must belong to the invoice school.")
    if academic_session.school_id != school.pk or term.school_id != school.pk:
        raise ValidationError(
            "Invoice academic records must belong to the invoice school."
        )
    if term.academic_session_id != academic_session.pk:
        raise ValidationError("The invoice term must belong to its academic session.")
    if not ParentStudentRelationship.objects.filter(
        school=school,
        parent=parent,
        student=student,
    ).exists():
        raise ValidationError("This parent is not linked to the invoiced student.")
    _authorize(actor, school)
    if (
        Invoice.objects.filter(
            school=school,
            student=student,
            academic_session=academic_session,
            term=term,
        )
        .exclude(status=Invoice.Status.CANCELLED)
        .exists()
    ):
        raise ValidationError(
            "An invoice already exists for this student, academic session, and term."
        )

    prepared_items = []
    subtotal = Decimal("0.00")
    for item in items:
        fee_structure = item["fee_structure"]
        quantity = item.get("quantity", 1)
        if fee_structure.school_id != school.pk:
            raise ValidationError("Fee structures must belong to the invoice school.")
        if not fee_structure.is_active:
            raise ValidationError("Archived fee structures cannot be invoiced.")
        if (
            fee_structure.academic_session_id != academic_session.pk
            or fee_structure.term_id != term.pk
        ):
            raise ValidationError("Fee structures must match the invoice period.")
        if not StudentEnrollment.objects.filter(
            school=school,
            student=student,
            academic_session=academic_session,
            class_level=fee_structure.class_level,
        ).exists():
            raise ValidationError(
                "The student must be enrolled in the fee structure's class and session."
            )
        if fee_structure.effective_from > issue_date or (
            fee_structure.effective_until and fee_structure.effective_until < issue_date
        ):
            raise ValidationError("A fee structure is not effective on the issue date.")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
            raise ValidationError({"quantity": "Quantity must be a positive integer."})

        unit_amount = _money(fee_structure.amount)
        line_total = _money(unit_amount * quantity)
        subtotal += line_total
        prepared_items.append((fee_structure, quantity, unit_amount, line_total))

    if not prepared_items:
        raise ValidationError("An invoice must contain at least one item.")
    subtotal = _money(subtotal)
    discount = _money(discount)
    if discount < 0 or discount > subtotal:
        raise ValidationError(
            {"discount": "Discount must be between zero and subtotal."}
        )
    if subtotal - discount <= 0:
        raise ValidationError("An issued invoice must have a positive total.")

    invoice = Invoice(
        school=school,
        student=student,
        parent=parent,
        academic_session=academic_session,
        term=term,
        invoice_number=invoice_number,
        issue_date=issue_date,
        due_date=due_date,
    )
    invoice.full_clean()
    invoice.save()

    for fee_structure, quantity, unit_amount, line_total in prepared_items:
        invoice_item = InvoiceItem(
            school=school,
            invoice=invoice,
            fee_category=fee_structure.fee_category,
            description=fee_structure.fee_category.name,
            quantity=quantity,
            unit_amount=unit_amount,
            total_amount=line_total,
        )
        invoice_item.full_clean()
        invoice_item.save()

    invoice.refresh_from_db()
    invoice.discount = discount
    invoice.total_amount = _money(invoice.subtotal - discount)
    invoice.balance_due = _money(invoice.total_amount - invoice.amount_paid)
    invoice.status = Invoice.Status.ISSUED if issue else Invoice.Status.DRAFT
    invoice.full_clean()
    invoice.save(
        update_fields=[
            "discount",
            "total_amount",
            "balance_due",
            "status",
            "updated_at",
        ]
    )
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CREATE,
        instance=invoice,
        new_values={
            "invoice_number": invoice.invoice_number,
            "student_id": str(student.pk),
            "parent_id": str(parent.pk),
            "subtotal": invoice.subtotal,
            "discount": invoice.discount,
            "total_amount": invoice.total_amount,
        },
    )
    return invoice


@transaction.atomic
def issue_invoice(*, invoice_id, school, actor):
    _authorize(actor, school)
    invoice = Invoice.objects.select_for_update().for_school(school).get(pk=invoice_id)
    if invoice.status != Invoice.Status.DRAFT:
        raise ValidationError("Only draft invoices can be issued.")
    if invoice.total_amount <= 0:
        raise ValidationError("An invoice must have a positive total before issuing.")
    previous = invoice.status
    invoice.status = Invoice.Status.ISSUED
    invoice.full_clean()
    invoice.save(update_fields=["status", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=invoice,
        previous_values={"status": previous},
        new_values={"status": invoice.status},
    )
    return invoice


@transaction.atomic
def update_draft_invoice(*, invoice_id, school, actor, **changes):
    _authorize(actor, school)
    invoice = Invoice.objects.select_for_update().for_school(school).get(pk=invoice_id)
    if invoice.status != Invoice.Status.DRAFT:
        raise ValidationError("Only draft invoices can be edited.")
    allowed = {"due_date", "discount"}
    if not changes or changes.keys() - allowed:
        raise ValidationError("Only draft due dates and discounts may be changed.")
    previous = {field: getattr(invoice, field) for field in changes}
    for field, value in changes.items():
        setattr(invoice, field, value)
    discount = _money(invoice.discount)
    if discount < 0 or discount > invoice.subtotal:
        raise ValidationError(
            {"discount": "Discount must be between zero and subtotal."}
        )
    invoice.discount = discount
    invoice.total_amount = _money(invoice.subtotal - discount)
    invoice.balance_due = _money(invoice.total_amount - invoice.amount_paid)
    invoice.full_clean()
    invoice.save(
        update_fields=[
            "due_date",
            "discount",
            "total_amount",
            "balance_due",
            "updated_at",
        ]
    )
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.UPDATE,
        instance=invoice,
        previous_values=previous,
        new_values=changes,
    )
    return invoice


@transaction.atomic
def cancel_invoice(*, invoice_id, school, actor=None):
    _authorize(actor, school)
    invoice = Invoice.objects.select_for_update().for_school(school).get(pk=invoice_id)
    if invoice.status in {Invoice.Status.PAID, Invoice.Status.CANCELLED}:
        raise ValidationError("A paid or cancelled invoice cannot be cancelled.")
    if invoice.amount_paid:
        raise ValidationError(
            "An invoice with payment allocations cannot be cancelled."
        )

    previous_status = invoice.status
    invoice.status = Invoice.Status.CANCELLED
    invoice.save(update_fields=["status", "updated_at"])
    record_audit_log(
        school=school,
        user=actor,
        action=AuditLog.Action.CANCEL,
        instance=invoice,
        previous_values={"status": previous_status},
        new_values={"status": invoice.status},
    )
    return invoice
