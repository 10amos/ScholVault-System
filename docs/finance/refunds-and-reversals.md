# Refunds and reversals

## Implemented scope

The current refund workflow supports only refunds of wallet-funded invoice
payments. A parent creates a request; authorized financial staff approve or
reject it; a different staff member must approve the request; financial staff
process an approved refund. Processing is atomic and idempotent.

A successful refund creates a new balanced journal:

- Debit: school settlement payable.
- Credit: parent wallet liability.

The original payment journal and invoice allocation are not edited or deleted.
The successful refund is recorded separately, and a database trigger reduces
the invoice's paid amount by successful refund amounts. The audit log records
request, approval/rejection, and processing actions.

## API

- `POST /api/v1/refunds/` with `original_payment_id`, `amount`, and `reason`,
  plus an `Idempotency-Key` header.
- `GET /api/v1/refunds/` and `GET /api/v1/refunds/{id}/`
- `POST /api/v1/refunds/{id}/approve/`
- `POST /api/v1/refunds/{id}/reject/` with a `reason`
- `POST /api/v1/refunds/{id}/process/`

Parents can request refunds only for their own wallet-funded invoice payments.
Only financial staff can approve, reject, or process. Refundable amounts are
reserved when a request is made so concurrent requests cannot exceed the
original payment.

## Not supported yet

Provider deposit refunds are not processed. The data model can refer to a
payment intent, but `process` explicitly rejects it until Paystack refund
capability, business eligibility, and the required settlement/accounting flow
are confirmed. Refunds for manually allocated payments remain unsupported
because those allocations do not have a source journal and no balanced
accounting/custody treatment has been defined.

## Adjustments and reversals

School administrators can list non-wallet ledger accounts with
`GET /api/v1/finance/adjustments/` and post a balanced adjustment with
`POST /api/v1/finance/adjustments/`. The request requires distinct school-owned
non-wallet debit and credit accounts, a positive two-decimal amount, a reason,
and an `Idempotency-Key`. Wallet accounts and accounts from another school are
rejected.

Finance staff can reverse an adjustment using
`POST /api/v1/finance/journals/{id}/reverse/` with a reason and
`Idempotency-Key`. The reversal is a new balanced journal; posted history is
not edited. This endpoint rejects deposits, invoice payments, refunds,
provider charges, and school settlements. Those require their respective
financial workflows.

Migrations `payments.0006_refund` and
`payments.0007_refund_invoice_invariants` create refund records and PostgreSQL
guards. Tests are in
`backend/apps/payments/test_wallet_invoice_payments.py`.
