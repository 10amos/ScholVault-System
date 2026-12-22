# Invoice payment allocation

## Status

**Checkpoint 6.5: IMPLEMENTED AND TESTED.** Every Phase 5 wallet-funded
invoice payment and Phase 6 scheduled collection links its allocation to the
posted ledger journal. Scheduled allocations additionally link the payment
plan and instalment.

## Model links and integrity

`InvoicePaymentAllocation.wallet_transaction` is a one-to-one protected link
to the posted `LedgerJournal`. `payment_plan` and `instalment` are optional,
but must be set together. Wallet allocations must have a journal link;
non-wallet allocations must not. The model validates that the journal,
invoice, payment, parent, school, reference, and amount agree.

Wallet-backed allocations are immutable through model `save()` and `delete()`
operations. Database uniqueness prevents one journal from being allocated
twice, and database checks enforce the wallet-journal and plan-instalment
pairs. The existing invoice balance update behavior remains authoritative.

Migration `payments.0009` backfills the new journal link from existing
`WalletInvoicePayment` records before adding the wallet-allocation constraint.
It aborts rather than guessing if a legacy wallet allocation has no matching
payment/journal evidence.

No separate allocation API or accounting treatment was introduced. Successful
wallet debits still use the Phase 5 journal posting service. Receipts and
allocation reporting continue to use existing payment history endpoints.

## Verification

```sh
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py test apps.collections apps.payments.test_wallet_invoice_payments
```
