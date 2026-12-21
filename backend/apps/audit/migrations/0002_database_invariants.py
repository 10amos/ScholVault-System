from django.db import migrations

FORWARD_SQL = """
CREATE FUNCTION scholvault_check_tenant_references() RETURNS trigger AS $$
DECLARE
    related_school uuid;
    related_session uuid;
    session_start date;
    session_end date;
    term_start date;
    term_end date;
BEGIN
    IF TG_TABLE_NAME = 'academics_term' THEN
        SELECT school_id, start_date, end_date
          INTO related_school, session_start, session_end
          FROM academics_academicsession WHERE id = NEW.academic_session_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'term session must belong to the same school';
        END IF;
        IF NEW.start_date < session_start OR NEW.end_date > session_end THEN
            RAISE EXCEPTION 'term dates must fall within the academic session';
        END IF;
    ELSIF TG_TABLE_NAME = 'parents_parent' THEN
        IF NOT EXISTS (
            SELECT 1 FROM accounts_schoolmembership
             WHERE school_id = NEW.school_id
               AND user_id = NEW.user_id
               AND role = 'PARENT'
               AND is_active
        ) THEN
            RAISE EXCEPTION 'parent user must have an active parent membership';
        END IF;
    ELSIF TG_TABLE_NAME = 'students_studentenrollment' THEN
        SELECT school_id INTO related_school FROM students_student
         WHERE id = NEW.student_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'enrollment student must belong to the same school';
        END IF;
        SELECT school_id INTO related_school FROM academics_academicsession
         WHERE id = NEW.academic_session_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'enrollment session must belong to the same school';
        END IF;
        SELECT start_date, end_date INTO session_start, session_end
          FROM academics_academicsession WHERE id = NEW.academic_session_id;
        IF NEW.enrollment_date < session_start
           OR NEW.enrollment_date > session_end
           OR (
               NEW.withdrawal_date IS NOT NULL
               AND (NEW.withdrawal_date < session_start OR NEW.withdrawal_date > session_end)
           ) THEN
            RAISE EXCEPTION 'enrollment dates must fall within the academic session';
        END IF;
        SELECT school_id INTO related_school FROM academics_class
         WHERE id = NEW.class_level_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'enrollment class must belong to the same school';
        END IF;
    ELSIF TG_TABLE_NAME = 'parents_parentstudentrelationship' THEN
        SELECT school_id INTO related_school FROM parents_parent
         WHERE id = NEW.parent_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'relationship parent must belong to the same school';
        END IF;
        SELECT school_id INTO related_school FROM students_student
         WHERE id = NEW.student_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'relationship student must belong to the same school';
        END IF;
    ELSIF TG_TABLE_NAME = 'fees_feestructure' THEN
        SELECT school_id INTO related_school FROM academics_academicsession
         WHERE id = NEW.academic_session_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'fee session must belong to the same school';
        END IF;
        SELECT school_id, academic_session_id
          INTO related_school, related_session
          FROM academics_term WHERE id = NEW.term_id;
        IF related_school IS DISTINCT FROM NEW.school_id
           OR related_session IS DISTINCT FROM NEW.academic_session_id THEN
            RAISE EXCEPTION 'fee term must belong to the same school and session';
        END IF;
        SELECT start_date, end_date INTO term_start, term_end
          FROM academics_term WHERE id = NEW.term_id;
        SELECT start_date, end_date INTO session_start, session_end
          FROM academics_academicsession WHERE id = NEW.academic_session_id;
        IF NOT EXISTS (
            SELECT 1 FROM academics_term
             WHERE id = NEW.term_id
               AND start_date >= session_start
               AND end_date <= session_end
        ) THEN
            RAISE EXCEPTION 'fee term dates must fall within the academic session';
        END IF;
        IF NEW.effective_from < term_start
           OR NEW.effective_from > term_end
           OR (
               NEW.effective_until IS NOT NULL
               AND NEW.effective_until > term_end
           ) THEN
            RAISE EXCEPTION 'fee effective dates must fall within the term';
        END IF;
        SELECT school_id INTO related_school FROM academics_class
         WHERE id = NEW.class_level_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'fee class must belong to the same school';
        END IF;
        SELECT school_id INTO related_school FROM fees_feecategory
         WHERE id = NEW.fee_category_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'fee category must belong to the same school';
        END IF;
    ELSIF TG_TABLE_NAME = 'invoices_invoice' THEN
        SELECT school_id INTO related_school FROM students_student
         WHERE id = NEW.student_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'invoice student must belong to the same school';
        END IF;
        SELECT school_id INTO related_school FROM parents_parent
         WHERE id = NEW.parent_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'invoice parent must belong to the same school';
        END IF;
        SELECT school_id INTO related_school FROM academics_academicsession
         WHERE id = NEW.academic_session_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'invoice session must belong to the same school';
        END IF;
        SELECT school_id, academic_session_id
          INTO related_school, related_session
          FROM academics_term WHERE id = NEW.term_id;
        IF related_school IS DISTINCT FROM NEW.school_id
           OR related_session IS DISTINCT FROM NEW.academic_session_id THEN
            RAISE EXCEPTION 'invoice term must belong to the same school and session';
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM parents_parentstudentrelationship
             WHERE school_id = NEW.school_id
               AND parent_id = NEW.parent_id
               AND student_id = NEW.student_id
        ) THEN
            RAISE EXCEPTION 'invoice parent must be linked to the student';
        END IF;
    ELSIF TG_TABLE_NAME = 'invoices_invoiceitem' THEN
        SELECT school_id INTO related_school FROM invoices_invoice
         WHERE id = NEW.invoice_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'invoice item invoice must belong to the same school';
        END IF;
        SELECT school_id INTO related_school FROM fees_feecategory
         WHERE id = NEW.fee_category_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'invoice item category must belong to the same school';
        END IF;
    ELSIF TG_TABLE_NAME = 'payments_invoicepaymentallocation' THEN
        SELECT school_id INTO related_school FROM invoices_invoice
         WHERE id = NEW.invoice_id;
        IF related_school IS DISTINCT FROM NEW.school_id THEN
            RAISE EXCEPTION 'payment allocation invoice must belong to the same school';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER academics_term_school_guard
    BEFORE INSERT OR UPDATE ON academics_term
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER parents_parent_membership_guard
    BEFORE INSERT OR UPDATE ON parents_parent
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER students_enrollment_school_guard
    BEFORE INSERT OR UPDATE ON students_studentenrollment
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER parents_relationship_school_guard
    BEFORE INSERT OR UPDATE ON parents_parentstudentrelationship
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER fees_structure_school_guard
    BEFORE INSERT OR UPDATE ON fees_feestructure
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER invoices_invoice_school_guard
    BEFORE INSERT OR UPDATE ON invoices_invoice
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER invoices_item_school_guard
    BEFORE INSERT OR UPDATE ON invoices_invoiceitem
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();
CREATE TRIGGER payments_allocation_school_guard
    BEFORE INSERT OR UPDATE ON payments_invoicepaymentallocation
    FOR EACH ROW EXECUTE FUNCTION scholvault_check_tenant_references();

CREATE FUNCTION scholvault_prevent_school_change() RETURNS trigger AS $$
BEGIN
    IF NEW.school_id IS DISTINCT FROM OLD.school_id THEN
        RAISE EXCEPTION 'tenant ownership cannot be changed';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER accounts_membership_tenant_immutable
    BEFORE UPDATE OF school_id ON accounts_schoolmembership
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER schools_settings_tenant_immutable
    BEFORE UPDATE OF school_id ON schools_schoolsettings
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER academics_session_tenant_immutable
    BEFORE UPDATE OF school_id ON academics_academicsession
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER academics_class_tenant_immutable
    BEFORE UPDATE OF school_id ON academics_class
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER academics_term_tenant_immutable
    BEFORE UPDATE OF school_id ON academics_term
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER students_student_tenant_immutable
    BEFORE UPDATE OF school_id ON students_student
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER students_enrollment_tenant_immutable
    BEFORE UPDATE OF school_id ON students_studentenrollment
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER parents_parent_tenant_immutable
    BEFORE UPDATE OF school_id ON parents_parent
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER parents_relationship_tenant_immutable
    BEFORE UPDATE OF school_id ON parents_parentstudentrelationship
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER fees_category_tenant_immutable
    BEFORE UPDATE OF school_id ON fees_feecategory
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER fees_structure_tenant_immutable
    BEFORE UPDATE OF school_id ON fees_feestructure
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER invoices_invoice_tenant_immutable
    BEFORE UPDATE OF school_id ON invoices_invoice
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER invoices_item_tenant_immutable
    BEFORE UPDATE OF school_id ON invoices_invoiceitem
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER payments_allocation_tenant_immutable
    BEFORE UPDATE OF school_id ON payments_invoicepaymentallocation
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();
CREATE TRIGGER audit_tenant_immutable
    BEFORE UPDATE OF school_id ON audit_auditlog
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_school_change();

CREATE FUNCTION scholvault_guard_fee_structure() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND (
        NEW.school_id IS DISTINCT FROM OLD.school_id
        OR NEW.academic_session_id IS DISTINCT FROM OLD.academic_session_id
        OR NEW.term_id IS DISTINCT FROM OLD.term_id
        OR NEW.class_level_id IS DISTINCT FROM OLD.class_level_id
        OR NEW.fee_category_id IS DISTINCT FROM OLD.fee_category_id
        OR NEW.amount IS DISTINCT FROM OLD.amount
        OR NEW.is_mandatory IS DISTINCT FROM OLD.is_mandatory
        OR NEW.effective_from IS DISTINCT FROM OLD.effective_from
        OR (
            OLD.effective_until IS NOT NULL
            AND NEW.effective_until IS DISTINCT FROM OLD.effective_until
        )
        OR (
            OLD.effective_until IS NULL
            AND NEW.effective_until IS NOT NULL
            AND NEW.effective_until < OLD.effective_from
        )
        OR (
            OLD.effective_until IS NOT NULL
            AND NEW.effective_until > OLD.effective_until
        )
    ) THEN
        RAISE EXCEPTION 'fee history is immutable; only close an open fee period';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER fees_structure_history_guard
    BEFORE UPDATE ON fees_feestructure
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_fee_structure();

CREATE FUNCTION scholvault_guard_invoice_item() RETURNS trigger AS $$
DECLARE
    target_invoice uuid;
    target_status varchar(16);
BEGIN
    IF TG_OP = 'DELETE' THEN
        target_invoice := OLD.invoice_id;
    ELSE
        target_invoice := NEW.invoice_id;
    END IF;
    SELECT status INTO target_status FROM invoices_invoice WHERE id = target_invoice;
    IF target_status IS DISTINCT FROM 'DRAFT' THEN
        RAISE EXCEPTION 'invoice items cannot be changed after invoice issuance';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.invoice_id IS DISTINCT FROM NEW.invoice_id THEN
        SELECT status INTO target_status FROM invoices_invoice WHERE id = OLD.invoice_id;
        IF target_status IS DISTINCT FROM 'DRAFT' THEN
            RAISE EXCEPTION 'issued invoice items cannot be moved';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER invoices_item_draft_guard
    BEFORE INSERT OR UPDATE OR DELETE ON invoices_invoiceitem
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_invoice_item();

CREATE FUNCTION scholvault_recalculate_invoice_items() RETURNS trigger AS $$
DECLARE
    target_invoice uuid;
BEGIN
    IF TG_OP = 'DELETE' THEN
        target_invoice := OLD.invoice_id;
    ELSE
        target_invoice := NEW.invoice_id;
    END IF;
    UPDATE invoices_invoice
       SET subtotal = COALESCE(
               (SELECT SUM(total_amount) FROM invoices_invoiceitem
                 WHERE invoice_id = target_invoice), 0
           ),
           total_amount = COALESCE(
               (SELECT SUM(total_amount) FROM invoices_invoiceitem
                 WHERE invoice_id = target_invoice), 0
           ) - discount,
           balance_due = COALESCE(
               (SELECT SUM(total_amount) FROM invoices_invoiceitem
                 WHERE invoice_id = target_invoice), 0
           ) - discount - amount_paid
     WHERE id = target_invoice;
    IF TG_OP = 'UPDATE' AND OLD.invoice_id IS DISTINCT FROM NEW.invoice_id THEN
        UPDATE invoices_invoice
           SET subtotal = COALESCE(
                   (SELECT SUM(total_amount) FROM invoices_invoiceitem
                     WHERE invoice_id = OLD.invoice_id), 0
               ),
               total_amount = COALESCE(
                   (SELECT SUM(total_amount) FROM invoices_invoiceitem
                     WHERE invoice_id = OLD.invoice_id), 0
               ) - discount,
               balance_due = COALESCE(
                   (SELECT SUM(total_amount) FROM invoices_invoiceitem
                     WHERE invoice_id = OLD.invoice_id), 0
               ) - discount - amount_paid
         WHERE id = OLD.invoice_id;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER invoices_item_recalculate
    AFTER INSERT OR UPDATE OR DELETE ON invoices_invoiceitem
    FOR EACH ROW EXECUTE FUNCTION scholvault_recalculate_invoice_items();

CREATE FUNCTION scholvault_guard_payment_allocation() RETURNS trigger AS $$
DECLARE
    invoice_status varchar(16);
    invoice_total numeric(12,2);
    invoice_paid numeric(12,2);
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'payment allocations are immutable';
    END IF;
    SELECT status, total_amount, amount_paid
      INTO invoice_status, invoice_total, invoice_paid
      FROM invoices_invoice WHERE id = NEW.invoice_id FOR UPDATE;
    IF invoice_status NOT IN ('ISSUED', 'PARTIALLY_PAID', 'OVERDUE') THEN
        RAISE EXCEPTION 'payments can only be allocated to issued invoices';
    END IF;
    IF invoice_paid + NEW.amount > invoice_total THEN
        RAISE EXCEPTION 'payment allocation exceeds invoice balance';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER payments_allocation_guard
    BEFORE INSERT OR UPDATE OR DELETE ON payments_invoicepaymentallocation
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_payment_allocation();

CREATE FUNCTION scholvault_recalculate_invoice_payment() RETURNS trigger AS $$
DECLARE
    paid numeric(12,2);
BEGIN
    SELECT COALESCE(SUM(amount), 0) INTO paid
      FROM payments_invoicepaymentallocation WHERE invoice_id = NEW.invoice_id;
    UPDATE invoices_invoice
       SET amount_paid = paid,
           balance_due = total_amount - paid,
           status = CASE
               WHEN paid = total_amount THEN 'PAID'
               WHEN paid > 0 THEN 'PARTIALLY_PAID'
               ELSE 'ISSUED'
           END
     WHERE id = NEW.invoice_id;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER payments_allocation_recalculate
    AFTER INSERT ON payments_invoicepaymentallocation
    FOR EACH ROW EXECUTE FUNCTION scholvault_recalculate_invoice_payment();

CREATE FUNCTION scholvault_guard_invoice() RETURNS trigger AS $$
DECLARE
    expected_subtotal numeric(12,2);
    expected_paid numeric(12,2);
BEGIN
    SELECT COALESCE(SUM(total_amount), 0) INTO expected_subtotal
      FROM invoices_invoiceitem WHERE invoice_id = NEW.id;
    SELECT COALESCE(SUM(amount), 0) INTO expected_paid
      FROM payments_invoicepaymentallocation WHERE invoice_id = NEW.id;
    IF NEW.subtotal IS DISTINCT FROM expected_subtotal
       OR NEW.amount_paid IS DISTINCT FROM expected_paid THEN
        RAISE EXCEPTION 'invoice totals must match their items and allocations';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status <> 'DRAFT' AND (
        NEW.school_id IS DISTINCT FROM OLD.school_id
        OR NEW.student_id IS DISTINCT FROM OLD.student_id
        OR NEW.parent_id IS DISTINCT FROM OLD.parent_id
        OR NEW.academic_session_id IS DISTINCT FROM OLD.academic_session_id
        OR NEW.term_id IS DISTINCT FROM OLD.term_id
        OR NEW.invoice_number IS DISTINCT FROM OLD.invoice_number
        OR NEW.issue_date IS DISTINCT FROM OLD.issue_date
        OR NEW.due_date IS DISTINCT FROM OLD.due_date
        OR NEW.subtotal IS DISTINCT FROM OLD.subtotal
        OR NEW.discount IS DISTINCT FROM OLD.discount
        OR NEW.total_amount IS DISTINCT FROM OLD.total_amount
    ) THEN
        RAISE EXCEPTION 'issued invoice details are immutable';
    END IF;
    IF NEW.status = 'CANCELLED' AND expected_paid <> 0 THEN
        RAISE EXCEPTION 'invoices with payments cannot be cancelled';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER invoices_totals_guard
    BEFORE INSERT OR UPDATE ON invoices_invoice
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_invoice();

CREATE FUNCTION scholvault_prevent_issued_invoice_delete() RETURNS trigger AS $$
BEGIN
    IF OLD.status <> 'DRAFT' THEN
        RAISE EXCEPTION 'issued invoices cannot be deleted';
    END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER invoices_delete_guard
    BEFORE DELETE ON invoices_invoice
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_issued_invoice_delete();

CREATE FUNCTION scholvault_prevent_audit_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit records are immutable';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER audit_immutable_guard
    BEFORE UPDATE OR DELETE ON audit_auditlog
    FOR EACH ROW EXECUTE FUNCTION scholvault_prevent_audit_mutation();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS audit_immutable_guard ON audit_auditlog;
DROP TRIGGER IF EXISTS audit_tenant_immutable ON audit_auditlog;
DROP TRIGGER IF EXISTS payments_allocation_tenant_immutable ON payments_invoicepaymentallocation;
DROP TRIGGER IF EXISTS invoices_item_tenant_immutable ON invoices_invoiceitem;
DROP TRIGGER IF EXISTS invoices_invoice_tenant_immutable ON invoices_invoice;
DROP TRIGGER IF EXISTS fees_structure_tenant_immutable ON fees_feestructure;
DROP TRIGGER IF EXISTS fees_category_tenant_immutable ON fees_feecategory;
DROP TRIGGER IF EXISTS parents_relationship_tenant_immutable ON parents_parentstudentrelationship;
DROP TRIGGER IF EXISTS parents_parent_tenant_immutable ON parents_parent;
DROP TRIGGER IF EXISTS students_enrollment_tenant_immutable ON students_studentenrollment;
DROP TRIGGER IF EXISTS students_student_tenant_immutable ON students_student;
DROP TRIGGER IF EXISTS academics_term_tenant_immutable ON academics_term;
DROP TRIGGER IF EXISTS academics_class_tenant_immutable ON academics_class;
DROP TRIGGER IF EXISTS academics_session_tenant_immutable ON academics_academicsession;
DROP TRIGGER IF EXISTS schools_settings_tenant_immutable ON schools_schoolsettings;
DROP TRIGGER IF EXISTS accounts_membership_tenant_immutable ON accounts_schoolmembership;
DROP TRIGGER IF EXISTS invoices_delete_guard ON invoices_invoice;
DROP TRIGGER IF EXISTS invoices_totals_guard ON invoices_invoice;
DROP TRIGGER IF EXISTS payments_allocation_recalculate ON payments_invoicepaymentallocation;
DROP TRIGGER IF EXISTS payments_allocation_guard ON payments_invoicepaymentallocation;
DROP TRIGGER IF EXISTS invoices_item_recalculate ON invoices_invoiceitem;
DROP TRIGGER IF EXISTS invoices_item_draft_guard ON invoices_invoiceitem;
DROP TRIGGER IF EXISTS fees_structure_history_guard ON fees_feestructure;
DROP TRIGGER IF EXISTS payments_allocation_school_guard ON payments_invoicepaymentallocation;
DROP TRIGGER IF EXISTS invoices_item_school_guard ON invoices_invoiceitem;
DROP TRIGGER IF EXISTS invoices_invoice_school_guard ON invoices_invoice;
DROP TRIGGER IF EXISTS fees_structure_school_guard ON fees_feestructure;
DROP TRIGGER IF EXISTS parents_relationship_school_guard ON parents_parentstudentrelationship;
DROP TRIGGER IF EXISTS students_enrollment_school_guard ON students_studentenrollment;
DROP TRIGGER IF EXISTS academics_term_school_guard ON academics_term;
DROP TRIGGER IF EXISTS parents_parent_membership_guard ON parents_parent;
DROP FUNCTION IF EXISTS scholvault_prevent_audit_mutation();
DROP FUNCTION IF EXISTS scholvault_prevent_school_change();
DROP FUNCTION IF EXISTS scholvault_prevent_issued_invoice_delete();
DROP FUNCTION IF EXISTS scholvault_guard_invoice();
DROP FUNCTION IF EXISTS scholvault_recalculate_invoice_payment();
DROP FUNCTION IF EXISTS scholvault_guard_payment_allocation();
DROP FUNCTION IF EXISTS scholvault_recalculate_invoice_items();
DROP FUNCTION IF EXISTS scholvault_guard_invoice_item();
DROP FUNCTION IF EXISTS scholvault_guard_fee_structure();
DROP FUNCTION IF EXISTS scholvault_check_tenant_references();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_admin_log_user_fk"),
        ("academics", "0001_initial"),
        ("audit", "0001_initial"),
        ("fees", "0001_initial"),
        ("invoices", "0001_initial"),
        ("parents", "0001_initial"),
        ("payments", "0001_initial"),
        ("students", "0001_initial"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
