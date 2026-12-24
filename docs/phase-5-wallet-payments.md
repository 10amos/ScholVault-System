# Phase 5: Wallet ledger and Paystack sandbox deposits

This is an incremental foundation, not a complete financial production
implementation. Parent wallet balances are derived from immutable, posted
double-entry ledger journals. The initial payment adapter is Paystack and is
intended for sandbox development only.

## Implemented

- One NGN wallet per parent and school, provisioned during parent registration;
  a migration backfills existing parent profiles.
- Wallet reads are scoped to the authenticated parent or finance staff in the
  active school. Wallet balance and transaction history are read-only APIs.
- Balanced ledger journals separate gateway clearing assets from parent wallet
  liabilities. Posted journals and entries are guarded against mutation and
  deletion in the database; reversals create new journals.
- Paystack hosted checkout initialization with a wallet-scoped idempotency key
  and unique ScholVault transaction reference.
- Server-side transaction verification before ledger posting. The frontend
  return URL is only a prompt to request backend verification.
- HMAC-SHA512 webhook signature validation, sanitized event persistence,
  duplicate event detection, and idempotent ledger posting.
- Parent wallet, deposit, transaction list, and transaction detail pages.
- Atomic full/partial wallet-funded invoice payments. The service debits parent
  wallet liability and credits school settlement payable, without classifying
  the amount as revenue. Parent invoice details include wallet payment,
  balance, history, and receipt controls.
- Approval-controlled refunds for wallet-funded invoice payments. Refund
  postings are new journals; original journals and allocations remain
  immutable. Successful invoice refunds update the invoice balance through a
  PostgreSQL trigger.
- Financial notification email tasks are scheduled only after a successful
  database commit.

## API

All paths are prefixed with `/api/v1`.

| Method and path | Access | Purpose |
| --- | --- | --- |
| `GET /wallets/` | Parent or finance staff | List wallets visible in the active school. |
| `GET /wallets/{id}/` | Wallet owner or finance staff | Read wallet details and derived balances. |
| `GET /wallets/{id}/balance/` | Wallet owner or finance staff | Read current and available balance. |
| `GET /wallets/{id}/transactions/` | Wallet owner or finance staff | Paginated posted ledger history. |
| `GET /wallets/transactions/{id}/` | Wallet owner or finance staff | Read a posted transaction. |
| `POST /payments/initialize/` | Authenticated parent | Initialize a wallet deposit with `wallet_id` and decimal `amount`; include an `Idempotency-Key` header. |
| `GET /payments/{reference}/status/` | Owning parent or finance staff | Ask the backend to verify status with Paystack and return the resulting intent. |
| `POST /payments/webhooks/paystack/` | Paystack webhook | Verify signature, verify the transaction with Paystack, and process once. |
| `GET/POST /payments/allocations/` | Finance staff to record; parent to read own records | Existing manual invoice payment allocation workflow. |
| `POST /invoices/{id}/pay/` | Owning parent | Pay an eligible invoice from the active wallet; requires `Idempotency-Key`. |
| `GET /invoices/{id}/balance/` | Invoice owner or finance staff | Read invoice paid and outstanding amounts. |
| `GET /invoices/{id}/payments/` | Invoice owner or finance staff | Read invoice payment history. |
| `GET /invoices/{id}/payments/{allocation_id}/receipt/` | Invoice owner or finance staff | Download a PDF payment receipt. |
| `POST /refunds/` | Owning parent | Request a refund for a wallet-funded invoice payment. |
| `GET /refunds/`, `GET /refunds/{id}/` | Parent or finance staff | Read visible refund requests. |
| `POST /refunds/{id}/approve/`, `/reject/`, `/process/` | Financial staff | Approve/reject a request or process an approved wallet invoice refund. |

Webhook request bodies are not retained verbatim. The application stores a
small allowlist of event fields and uses a SHA-256 body digest as a webhook
deduplication key. Every deposit is independently checked with Paystack and
uses a unique ledger reference, so duplicate webhook delivery cannot credit a
wallet twice.

The wallet transaction endpoint accepts `search`, `transaction_type`,
`date_from`, `date_to`, `limit`, and `offset` query parameters. Provider
intents and sanitized webhook events are available in Django Admin as
read-only investigation records.

## Configuration and local sandbox workflow

Set these backend variables in the root `.env` used by Docker Compose and in
`backend/.env` when running Django outside Docker:

```dotenv
PAYMENT_PROVIDER=PAYSTACK
PAYSTACK_SECRET_KEY=replace-with-a-paystack-test-secret
PAYSTACK_API_BASE_URL=https://api.paystack.co
FRONTEND_URL=http://localhost:3000
```

Use only a Paystack **test** secret key in local development. The key stays on
the backend and must not use a `NEXT_PUBLIC_` prefix. Ensure the backend has
outbound HTTPS access to Paystack and that webhook testing uses a trusted
Paystack test webhook/signature. Do not expose the development webhook to
untrusted traffic as a production endpoint.

1. Copy the root `.env.example` to `.env`, set local database credentials and a
   Paystack test secret, then run `docker compose up --build`.
2. Apply migrations with `docker compose exec backend python manage.py migrate`.
3. Create a school, a parent account, and a parent-school membership through
   the existing portal workflows. Parent registration provisions its wallet.
4. Sign in as that parent, select the school in the parent portal, and open
   `/parent/wallet/deposit`.
5. Enter a sandbox amount and continue to Paystack's hosted checkout. Use
   Paystack's current sandbox test payment details.
6. After checkout, the return page calls the authenticated status endpoint;
   the backend verifies the reference with Paystack and posts a balanced
   journal only for a matching successful NGN payment.
7. Check the wallet transaction list and ledger/admin records. For webhook
   testing, configure the provider's test webhook to reach
   `/api/v1/payments/webhooks/paystack/`; a webhook alone does not credit funds
   without successful server-side verification.

### Using Flutterwave

Set `PAYMENT_PROVIDER=FLUTTERWAVE`, `FLUTTERWAVE_SECRET_KEY` (a `FLWSECK_TEST-`
key; live keys are rejected) and `FLUTTERWAVE_SECRET_HASH`. In the Flutterwave
dashboard, set the webhook URL to `/api/v1/payments/webhooks/flutterwave/` and
the secret hash to the same value as `FLUTTERWAVE_SECRET_HASH`. Deposits use
Flutterwave Standard checkout; after redirect the return page passes
`transaction_id`, which the backend verifies server-side (amount, currency and
`tx_ref`) before crediting the wallet. Webhooks (`charge.completed`) are also
verified server-side and are idempotent.

## Celery notification

`apps.notifications.tasks.send_financial_notification` sends a generic
successful/failed deposit email after commit. Configure the existing email
backend and run the Celery worker to deliver notifications. The code does not
send payment secrets or card data in messages. No scheduled reconciliation
task is present yet.

## Deferred and unverified

- Dedicated virtual bank accounts are not implemented. Provider eligibility,
  approved business arrangement, custody, settlement, and compliance terms
  have not been established; no account details are fabricated.
- Provider deposit refunds remain blocked until provider capabilities and
  eligibility are verified. No reconciliation engine, discrepancy
  investigations, scheduled financial tasks, finance dashboards, financial
  exports, settlement records, or provider-fee reporting are implemented.
- General journal adjustment/reversal APIs and refunds for manually allocated
  invoice payments are not included. The current refund workflow covers
  wallet-funded invoice payments only.
- The wallet ledger does not establish a licensed custody arrangement and is
  not a substitute for one. Do not use this code to hold or settle live funds.
- No production transaction limits, fraud controls, dispute/chargeback
  workflow, webhook endpoint monitoring, or live-provider deployment
  certification is included.
- Paystack documentation and eligibility for the proposed wallet/virtual
  account business model must be confirmed directly with Paystack and qualified
  Nigerian legal/compliance advisers before any live processing.

## Validation commands

```sh
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test apps.wallets apps.payments
docker compose exec backend python manage.py test --noinput \
  apps.payments.test_wallet_invoice_payments.ConcurrentFinancialOperationTests
docker compose exec backend ruff check .
docker compose exec backend black --check .
docker compose exec frontend npm run lint
docker compose exec frontend npm run typecheck
docker compose exec frontend npm test
docker compose exec frontend npm run build
```
