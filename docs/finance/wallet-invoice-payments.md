# Wallet-funded invoice payments

Parents can make full or partial payments from an active ScholVault wallet to
an eligible invoice belonging to that parent in the active school.

## Processing and accounting

`apps.payments.wallet_invoice_services.pay_invoice_from_wallet` performs the
operation atomically. It locks the wallet and invoice, checks ownership and
school scope, validates invoice status and remaining balance, derives the
available balance from posted ledger entries, and posts:

- Debit: the parent's wallet-liability account.
- Credit: the school's settlement-payable account.

The credit is not classified as revenue. The same transaction creates the
`WALLET` invoice allocation and immutable `WalletInvoicePayment` record. The
allocation trigger updates invoice paid and outstanding amounts. Notifications
are queued after commit.

Idempotency keys are unique per wallet. A repeated key with the same invoice
and amount returns the existing payment; different payment details are
rejected. Wallet and invoice row locks serialize concurrent attempts.

## API

- `POST /api/v1/invoices/{id}/pay/`, JSON `{"amount":"25.00"}` and required
  `Idempotency-Key` header.
- `GET /api/v1/invoices/{id}/balance/`
- `GET /api/v1/invoices/{id}/payments/`
- `GET /api/v1/invoices/{id}/payments/{allocation_id}/receipt/`
- `GET /api/v1/wallets/{id}/transactions/`

Only the invoice's linked parent can make a wallet payment. Finance staff can
read invoice payment history and receipts under the active school. The payment
API is rate-limited with the `wallet_invoice_payment` scope.

## Migrations and tests

Migrations `payments.0004_walletinvoicepayment` and
`payments.0005_wallet_invoice_payment_guards` add the payment record,
idempotency constraints, tenant consistency checks, and immutability trigger.
Run:

```sh
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py test apps.payments.test_wallet_invoice_payments
```

PostgreSQL concurrency tests are in the same test module and use
`TransactionTestCase` with independent database connections; SQLite does not
validate their locking behavior.
