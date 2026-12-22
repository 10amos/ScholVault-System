# Parent payment authorization

## Status

**Checkpoint 6.3: IMPLEMENTED AND TESTED.** A payment plan starts pending and
cannot be collected until the parent explicitly confirms the current consent
terms. Wallet creation, registration, invoices, and past payments do not
authorize deductions.

## Parent consent workflow

1. Read the plan and its read-only instalment schedule.
2. Read `GET /api/v1/payment-plans/{id}/authorization-terms/`.
3. Explicitly confirm the returned `terms_version` using
   `POST /api/v1/payment-plans/{id}/authorize/`.
4. ScholVault creates an immutable authorization snapshot and marks the plan
   active in the same database transaction.
5. The parent can list authorization history and withdraw an active
   authorization.

The request must include `confirmed: true` and the current terms version
(`phase6-v1`). The server stores the exact terms, user, timestamp, wallet,
school, plan, invoice, authorized amount, frequency, and instalment schedule
in the consent record. The selected wallet must belong to the same parent and
school and be active. Authorization expiry is bounded by the policy due date.

## Withdrawal

`POST /api/v1/payment-authorizations/{id}/withdraw/` marks the authorization
withdrawn and pauses the plan atomically. Repeated withdrawal is safe and
returns the existing record. Authorization terms are immutable; withdrawing
does not erase the consent history. The automated debit service locks and
rechecks the authorization immediately before posting. A withdrawn or expired
authorization cannot be used for a later collection.

## API access

- `GET /api/v1/payment-authorizations/` lists the parent's own history.
- `GET /api/v1/payment-authorizations/{id}/` shows the parent's own
  authorization and stored terms.
- Active-school finance staff can read the school's authorization records.
- Only the owning parent can authorize or withdraw their plan.

Creation and withdrawal are audit logged. A notification email is queued only
after a successful authorization commit. This checkpoint does not itself
execute wallet deductions; the debit engine is documented in
[`wallet-debit-engine.md`](./wallet-debit-engine.md).
