from django.db import migrations

FORWARD_SQL = """
CREATE FUNCTION scholvault_guard_wallet_scope() RETURNS trigger AS $$
DECLARE
    parent_school uuid;
BEGIN
    SELECT school_id INTO parent_school
      FROM parents_parent WHERE id = NEW.parent_id;
    IF parent_school IS NULL OR parent_school <> NEW.school_id THEN
        RAISE EXCEPTION 'wallet parent must belong to the wallet school';
    END IF;
    IF NEW.currency <> 'NGN' THEN
        RAISE EXCEPTION 'only NGN wallets are currently supported';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER wallets_scope_guard
    BEFORE INSERT OR UPDATE ON wallets_wallet
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_wallet_scope();

CREATE FUNCTION scholvault_guard_ledger_account_scope() RETURNS trigger AS $$
DECLARE
    wallet_school uuid;
    wallet_parent uuid;
    wallet_currency varchar(3);
    parent_school uuid;
BEGIN
    IF NEW.wallet_id IS NOT NULL THEN
        SELECT school_id, parent_id, currency
          INTO wallet_school, wallet_parent, wallet_currency
          FROM wallets_wallet WHERE id = NEW.wallet_id;
        IF wallet_school IS NULL
           OR wallet_school <> NEW.school_id
           OR wallet_parent <> NEW.parent_id
           OR wallet_currency <> NEW.currency
           OR NEW.kind <> 'PARENT_WALLET_LIABILITY' THEN
            RAISE EXCEPTION 'wallet ledger account scope is invalid';
        END IF;
    ELSIF NEW.parent_id IS NOT NULL THEN
        SELECT school_id INTO parent_school
          FROM parents_parent WHERE id = NEW.parent_id;
        IF parent_school IS NULL OR parent_school <> NEW.school_id THEN
            RAISE EXCEPTION 'ledger account parent must belong to its school';
        END IF;
    ELSIF NEW.kind = 'PARENT_WALLET_LIABILITY' THEN
        RAISE EXCEPTION 'parent wallet liability account requires a wallet';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER ledger_account_scope_guard
    BEFORE INSERT OR UPDATE ON ledger_ledgeraccount
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_ledger_account_scope();

CREATE FUNCTION scholvault_guard_ledger_journal() RETURNS trigger AS $$
DECLARE
    wallet_school uuid;
    wallet_parent uuid;
    wallet_currency varchar(3);
    parent_school uuid;
    reversal_school uuid;
    reversal_currency varchar(3);
    reversal_status varchar(8);
    entry_count integer;
    account_count integer;
    debit_total numeric(14,2);
    credit_total numeric(14,2);
    valid_entry_count integer;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status = 'POSTED' THEN
            RAISE EXCEPTION 'posted ledger journals are immutable';
        END IF;
        RETURN OLD;
    END IF;

    IF TG_OP = 'UPDATE' AND OLD.status = 'POSTED' THEN
        RAISE EXCEPTION 'posted ledger journals are immutable';
    END IF;
    IF TG_OP = 'INSERT' AND NEW.status = 'POSTED' THEN
        RAISE EXCEPTION 'journals must be posted after balanced entries are added';
    END IF;

    IF NEW.wallet_id IS NOT NULL THEN
        SELECT school_id, parent_id, currency
          INTO wallet_school, wallet_parent, wallet_currency
          FROM wallets_wallet WHERE id = NEW.wallet_id;
        IF wallet_school IS NULL
           OR wallet_school <> NEW.school_id
           OR wallet_parent <> NEW.parent_id
           OR wallet_currency <> NEW.currency THEN
            RAISE EXCEPTION 'ledger journal wallet scope is invalid';
        END IF;
    END IF;
    IF NEW.parent_id IS NOT NULL THEN
        SELECT school_id INTO parent_school
          FROM parents_parent WHERE id = NEW.parent_id;
        IF parent_school IS NULL OR parent_school <> NEW.school_id THEN
            RAISE EXCEPTION 'ledger journal parent must belong to its school';
        END IF;
    END IF;
    IF NEW.reversal_of_id IS NOT NULL THEN
        SELECT school_id, currency, status
          INTO reversal_school, reversal_currency, reversal_status
          FROM ledger_ledgerjournal WHERE id = NEW.reversal_of_id;
        IF reversal_school IS NULL
           OR reversal_school <> NEW.school_id
           OR reversal_currency <> NEW.currency
           OR reversal_status <> 'POSTED' THEN
            RAISE EXCEPTION 'reversal must reference a posted journal in scope';
        END IF;
    END IF;

    IF NEW.status = 'POSTED' THEN
        SELECT COUNT(*),
               COUNT(DISTINCT e.account_id),
               COALESCE(SUM(e.amount) FILTER (WHERE e.side = 'DEBIT'), 0),
               COALESCE(SUM(e.amount) FILTER (WHERE e.side = 'CREDIT'), 0),
               COUNT(*) FILTER (
                   WHERE a.school_id = NEW.school_id
                     AND a.currency = NEW.currency
               )
          INTO entry_count, account_count, debit_total, credit_total, valid_entry_count
          FROM ledger_ledgerentry e
          JOIN ledger_ledgeraccount a ON a.id = e.account_id
         WHERE e.journal_id = NEW.id;
        IF entry_count < 2 OR account_count < 2
           OR valid_entry_count <> entry_count
           OR debit_total <> NEW.amount
           OR credit_total <> NEW.amount THEN
            RAISE EXCEPTION 'posted ledger journal must balance to its amount';
        END IF;
        NEW.posted_at = COALESCE(NEW.posted_at, CURRENT_TIMESTAMP);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER ledger_journal_guard
    BEFORE INSERT OR UPDATE OR DELETE ON ledger_ledgerjournal
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_ledger_journal();

CREATE FUNCTION scholvault_guard_ledger_entry() RETURNS trigger AS $$
DECLARE
    journal_status varchar(8);
    journal_school uuid;
    journal_currency varchar(3);
    account_school uuid;
    account_currency varchar(3);
    old_status varchar(8);
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        SELECT status INTO old_status
          FROM ledger_ledgerjournal WHERE id = OLD.journal_id;
        IF old_status = 'POSTED' THEN
            RAISE EXCEPTION 'entries for posted ledger journals are immutable';
        END IF;
        IF TG_OP = 'DELETE' THEN
            RETURN OLD;
        END IF;
    END IF;

    SELECT status, school_id, currency
      INTO journal_status, journal_school, journal_currency
      FROM ledger_ledgerjournal WHERE id = NEW.journal_id;
    SELECT school_id, currency
      INTO account_school, account_currency
      FROM ledger_ledgeraccount WHERE id = NEW.account_id;
    IF journal_status <> 'DRAFT'
       OR journal_school IS NULL
       OR journal_school <> account_school
       OR journal_currency <> account_currency THEN
        RAISE EXCEPTION 'ledger entry must match a draft journal and account scope';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER ledger_entry_guard
    BEFORE INSERT OR UPDATE OR DELETE ON ledger_ledgerentry
    FOR EACH ROW EXECUTE FUNCTION scholvault_guard_ledger_entry();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS ledger_entry_guard ON ledger_ledgerentry;
DROP FUNCTION IF EXISTS scholvault_guard_ledger_entry();
DROP TRIGGER IF EXISTS ledger_journal_guard ON ledger_ledgerjournal;
DROP FUNCTION IF EXISTS scholvault_guard_ledger_journal();
DROP TRIGGER IF EXISTS ledger_account_scope_guard ON ledger_ledgeraccount;
DROP FUNCTION IF EXISTS scholvault_guard_ledger_account_scope();
DROP TRIGGER IF EXISTS wallets_scope_guard ON wallets_wallet;
DROP FUNCTION IF EXISTS scholvault_guard_wallet_scope();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0002_initial"),
        ("wallets", "0001_initial"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
