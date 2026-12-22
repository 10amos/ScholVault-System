from django.db import migrations

FORWARD_SQL = """
CREATE FUNCTION scholvault_guard_wallet_invoice_payment() RETURNS trigger AS $$
DECLARE
    wallet_school uuid;
    wallet_parent uuid;
    wallet_currency varchar(3);
    parent_school uuid;
    parent_user uuid;
    invoice_school uuid;
    invoice_parent uuid;
    allocation_school uuid;
    allocation_invoice uuid;
    allocation_reference varchar(100);
    allocation_amount numeric(12,2);
    allocation_method varchar(16);
    journal_school uuid;
    journal_wallet uuid;
    journal_parent uuid;
    journal_reference varchar(100);
    journal_amount numeric(14,2);
    journal_currency varchar(3);
    journal_type varchar(24);
    journal_status varchar(8);
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        RAISE EXCEPTION 'wallet invoice payment records are immutable';
    END IF;

    SELECT school_id, parent_id, currency
      INTO wallet_school, wallet_parent, wallet_currency
      FROM wallets_wallet WHERE id = NEW.wallet_id;
    SELECT school_id, user_id
      INTO parent_school, parent_user
      FROM parents_parent WHERE id = NEW.parent_id;
    SELECT school_id, parent_id
      INTO invoice_school, invoice_parent
      FROM invoices_invoice WHERE id = NEW.invoice_id;
    SELECT school_id, invoice_id, reference, amount, payment_method
      INTO allocation_school, allocation_invoice, allocation_reference,
           allocation_amount, allocation_method
      FROM payments_invoicepaymentallocation WHERE id = NEW.allocation_id;
    SELECT school_id, wallet_id, parent_id, reference, amount, currency,
           transaction_type, status
      INTO journal_school, journal_wallet, journal_parent, journal_reference,
           journal_amount, journal_currency, journal_type, journal_status
      FROM ledger_ledgerjournal WHERE id = NEW.journal_id;

    IF wallet_school IS NULL OR wallet_school <> NEW.school_id
       OR wallet_parent <> NEW.parent_id
       OR wallet_currency <> NEW.currency
       OR parent_school <> NEW.school_id
       OR invoice_school <> NEW.school_id
       OR invoice_parent <> NEW.parent_id
       OR parent_user <> NEW.initiated_by_id
       OR allocation_school <> NEW.school_id
       OR allocation_invoice <> NEW.invoice_id
       OR allocation_reference <> NEW.reference
       OR allocation_amount <> NEW.amount
       OR allocation_method <> 'WALLET'
       OR journal_school <> NEW.school_id
       OR journal_wallet <> NEW.wallet_id
       OR journal_parent <> NEW.parent_id
       OR journal_reference <> NEW.reference
       OR journal_amount <> NEW.amount
       OR journal_currency <> NEW.currency
       OR journal_type <> 'FEE_PAYMENT'
       OR journal_status <> 'POSTED' THEN
        RAISE EXCEPTION 'wallet invoice payment references are inconsistent';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER payments_wallet_invoice_payment_guard
    BEFORE INSERT OR UPDATE OR DELETE ON payments_walletinvoicepayment
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_wallet_invoice_payment();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS payments_wallet_invoice_payment_guard
    ON payments_walletinvoicepayment;
DROP FUNCTION IF EXISTS scholvault_guard_wallet_invoice_payment();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("payments", "0004_walletinvoicepayment"),
        ("ledger", "0004_ledgerjournal_recorded_by"),
        ("wallets", "0002_backfill_parent_wallets"),
        ("invoices", "0002_invoice_invoices_partial_payment_valid_and_more"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
