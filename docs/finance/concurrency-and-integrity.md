# Concurrency and financial integrity

Wallet-funded invoice payment and refund services use PostgreSQL transactions
and `select_for_update()` locks. Database uniqueness constraints protect
wallet-scoped idempotency keys. Posted journals remain immutable; corrections
are represented by new entries.

PostgreSQL-only concurrency tests in
`backend/apps/payments/test_wallet_invoice_payments.py` use
`TransactionTestCase`, independent worker connections, and synchronization
barriers. They exercise:

- Simultaneous processing of the same verified Paystack deposit.
- Simultaneous retries of one wallet invoice payment idempotency key.
- Competing distinct invoice payments that could overpay an invoice.
- Simultaneous processing of one approved refund.
- Competing refund requests exceeding an original payment.

Run them against the Compose PostgreSQL service:

```sh
docker compose exec backend python manage.py test --noinput \
  apps.payments.test_wallet_invoice_payments.ConcurrentFinancialOperationTests
```

SQLite is intentionally excluded from concurrency verification. Existing
sequential webhook deduplication tests remain in `apps.payments.tests`.

These tests do not establish production-grade load capacity, provider outage
recovery, or an approved funds-custody model.
