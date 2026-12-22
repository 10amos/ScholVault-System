# Wallet debit engine

## Status

**Checkpoint 6.4: IMPLEMENTED AND TESTED.** The internal
`execute_scheduled_collection(payment_plan_id, instalment_id, idempotency_key)`
service can execute one due instalment. No public manual-execution API or
Celery scheduler is enabled yet.

## Financial posting

Automated collection delegates posting to
`apps.payments.wallet_invoice_services.pay_invoice_from_wallet`, the existing
Phase 5 wallet-to-invoice service. It creates the wallet debit through the
double-entry ledger and an invoice allocation in one database transaction.
The collection code does not write wallet balances or create journal entries
independently.

The service rechecks school, parent, invoice, plan, instalment, wallet, policy,
schedule, invoice balance, and explicit authorization. A withdrawn, expired,
suspended, or mismatched authorization prevents posting. Collection dates and
authorization expiry use the school's configured timezone, defaulting to
`Africa/Lagos`.

The executor locks the plan and instalment before processing. The posting
service locks the wallet and invoice and revalidates the plan authorization
and due date before it posts. This serializes competing instalments and keeps
wallet and invoice updates atomic. Partial collection is permitted only when
the school policy allows it; otherwise insufficient funds record a failed
attempt and do not post a journal.

## Attempts and idempotency

`CollectionAttempt` preserves the scheduled amount, parties, references,
attempt number, times, status, failure reason, and successful wallet payment.
Attempts are retained; terminal attempt details cannot be changed through the
model API.

PostgreSQL enforces a unique idempotency key per school and a unique attempt
number per plan/instalment. Repeating a completed idempotency key returns its
original attempt. A separate concurrent request cannot debit an instalment
twice: it must acquire the plan/instalment locks and recheck the remaining
allocation balance.

Insufficient funds, invalid plans, unavailable wallets, withdrawn
authorizations, not-yet-due instalments, cancelled invoices, and already-paid
invoices are recorded as failed attempts. Failure email is queued after the
failure record commits. Retry scheduling, permanent/temporary retry rules,
and notification delivery tracking are not implemented yet.

## Operations and tests

There is deliberately no `POST /api/v1/collections/execute/` endpoint. The
service is an internal integration point until role restrictions, Celery
scheduling, and bounded retry behavior are implemented.

Run the PostgreSQL-backed service and concurrency tests with:

```sh
docker compose exec backend python manage.py test apps.collections apps.payments.test_wallet_invoice_payments
```

The concurrency tests use separate database connections and are skipped on
non-PostgreSQL databases.
