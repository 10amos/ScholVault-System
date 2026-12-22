from django.db import migrations

FORWARD_SQL = """
CREATE OR REPLACE FUNCTION scholvault_guard_invoice() RETURNS trigger AS $$
DECLARE
    expected_subtotal numeric(12,2);
    expected_paid numeric(12,2);
BEGIN
    SELECT COALESCE(SUM(total_amount), 0) INTO expected_subtotal
      FROM invoices_invoiceitem WHERE invoice_id = NEW.id;
    SELECT COALESCE(SUM(amount), 0) - COALESCE((
        SELECT SUM(amount) FROM payments_refund
         WHERE invoice_id = NEW.id AND status = 'SUCCESSFUL'
    ), 0) INTO expected_paid
      FROM payments_invoicepaymentallocation WHERE invoice_id = NEW.id;
    IF NEW.subtotal IS DISTINCT FROM expected_subtotal
       OR NEW.amount_paid IS DISTINCT FROM expected_paid THEN
        RAISE EXCEPTION 'invoice totals must match their items, payments, and refunds';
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

CREATE FUNCTION scholvault_guard_refund() RETURNS trigger AS $$
DECLARE
    wallet_school uuid;
    wallet_parent uuid;
    wallet_currency varchar(3);
    source_school uuid;
    source_parent uuid;
    source_wallet uuid;
    source_invoice uuid;
    source_amount numeric(12,2);
    source_status varchar(16);
    journal_school uuid;
    journal_wallet uuid;
    journal_parent uuid;
    journal_reference varchar(100);
    journal_amount numeric(14,2);
    journal_currency varchar(3);
    journal_type varchar(24);
    journal_status varchar(8);
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'refund records cannot be deleted';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status IN ('SUCCESSFUL', 'REJECTED', 'CANCELLED')
       AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'terminal refund records are immutable';
    END IF;

    SELECT school_id, parent_id, currency
      INTO wallet_school, wallet_parent, wallet_currency
      FROM wallets_wallet WHERE id = NEW.wallet_id;
    IF NEW.original_payment_id IS NOT NULL THEN
        SELECT school_id, parent_id, wallet_id, invoice_id, amount
          INTO source_school, source_parent, source_wallet, source_invoice,
               source_amount
          FROM payments_walletinvoicepayment
         WHERE id = NEW.original_payment_id;
    ELSE
        SELECT school_id, parent_id, wallet_id, NULL, amount, status
          INTO source_school, source_parent, source_wallet, source_invoice,
               source_amount, source_status
          FROM payments_paymentintent
         WHERE id = NEW.payment_intent_id;
        IF source_status <> 'SUCCESSFUL' THEN
            RAISE EXCEPTION 'only successful deposits may be refunded';
        END IF;
    END IF;
    IF wallet_school IS NULL OR wallet_school <> NEW.school_id
       OR wallet_parent <> NEW.parent_id
       OR wallet_currency <> NEW.currency
       OR source_school <> NEW.school_id
       OR source_parent <> NEW.parent_id
       OR source_wallet <> NEW.wallet_id
       OR source_invoice IS DISTINCT FROM NEW.invoice_id
       OR source_amount < NEW.amount THEN
        RAISE EXCEPTION 'refund references are inconsistent';
    END IF;

    IF NEW.status = 'SUCCESSFUL' THEN
        SELECT school_id, wallet_id, parent_id, reference, amount, currency,
               transaction_type, status
          INTO journal_school, journal_wallet, journal_parent, journal_reference,
               journal_amount, journal_currency, journal_type, journal_status
          FROM ledger_ledgerjournal WHERE id = NEW.journal_id;
        IF journal_school <> NEW.school_id OR journal_wallet <> NEW.wallet_id
           OR journal_parent <> NEW.parent_id
           OR journal_reference <> NEW.refund_reference
           OR journal_amount <> NEW.amount
           OR journal_currency <> NEW.currency
           OR journal_type <> 'REFUND'
           OR journal_status <> 'POSTED' THEN
            RAISE EXCEPTION 'successful refund requires a matching posted journal';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER payments_refund_guard
    BEFORE INSERT OR UPDATE OR DELETE ON payments_refund
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_refund();

CREATE FUNCTION scholvault_recalculate_invoice_refund() RETURNS trigger AS $$
DECLARE
    paid numeric(12,2);
BEGIN
    IF NEW.status = 'SUCCESSFUL' AND OLD.status <> 'SUCCESSFUL'
       AND NEW.invoice_id IS NOT NULL THEN
        SELECT COALESCE(SUM(allocation.amount), 0) - COALESCE((
            SELECT SUM(refund.amount) FROM payments_refund refund
             WHERE refund.invoice_id = NEW.invoice_id
               AND refund.status = 'SUCCESSFUL'
        ), 0) INTO paid
          FROM payments_invoicepaymentallocation allocation
         WHERE allocation.invoice_id = NEW.invoice_id;
        UPDATE invoices_invoice
           SET amount_paid = paid,
               balance_due = total_amount - paid,
               status = CASE
                   WHEN paid = total_amount THEN 'PAID'
                   WHEN paid > 0 THEN 'PARTIALLY_PAID'
                   ELSE 'ISSUED'
               END
         WHERE id = NEW.invoice_id;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER payments_refund_recalculate
    AFTER UPDATE OF status ON payments_refund
    FOR EACH ROW EXECUTE FUNCTION scholvault_recalculate_invoice_refund();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS payments_refund_recalculate ON payments_refund;
DROP TRIGGER IF EXISTS payments_refund_guard ON payments_refund;
DROP FUNCTION IF EXISTS scholvault_recalculate_invoice_refund();
DROP FUNCTION IF EXISTS scholvault_guard_refund();

CREATE OR REPLACE FUNCTION scholvault_guard_invoice() RETURNS trigger AS $$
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
"""


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0002_database_invariants"),
        ("payments", "0006_refund"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
