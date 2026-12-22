# Parent payment plans

## Status

**Checkpoint 6.2: IMPLEMENTED AND TESTED.** Parents can create invoice-bound
plans from a scheduled or active, matching school policy. Plans begin in
`PENDING` and cannot collect until a parent explicitly authorizes the plan.

## Rules

A parent can plan only an invoice assigned to them, for a student linked to
their school parent profile, with an outstanding balance and an eligible
invoice status. The selected policy must match the invoice's academic session,
term, fee category, and (when specified) the student's current class. Because
invoice allocations are currently invoice-wide, a policy targeting one fee
category is accepted only when that is the invoice's only category.

The plan's `total_amount` is the invoice balance at plan creation, rather than
the original gross invoice total; pre-existing successful allocations are
therefore not rescheduled. Instalment amounts use `Decimal` and total exactly
to that balance. The final instalment absorbs cent-rounding differences.
Monthly dates are calculated from the first collection date with month-end
clamping; weekly dates are seven days apart. One-time and termly plans use one
instalment; custom plans require strictly increasing dates and explicit
amounts. All instalments must be inside the policy collection window.

Only one pending, active, or paused plan may exist for an invoice. A plan
cannot be edited or deleted through the API. Payment totals are later updated
from successful invoice allocations, not wallet balance snapshots.

## API

- `GET /api/v1/payment-plans/` lists the active parent's plans; finance staff
  can list plans for the active school.
- `POST /api/v1/payment-plans/` creates a pending plan. Supply `invoice_id`,
  `collection_policy_id`, `frequency`, and either `instalment_count` for
  generated weekly/monthly dates or `instalments` for a custom schedule.
- `GET /api/v1/payment-plans/{id}/` returns the plan and its read-only
  instalments.

Lists use the shared optional limit/offset pagination. Parent ownership and
active-school isolation are enforced by the API and creation service.

## Database

`ParentPaymentPlan` stores the invoice balance snapshot and plan lifecycle.
`PaymentInstalment` stores ordered due dates, amounts, paid totals, and status.
Database constraints bound instalment counts, prevent duplicate plan
instalment numbers, enforce monetary invariants, and prevent multiple open
plans for one invoice.

Run:

```sh
docker compose exec backend python manage.py test apps.collections
```

Scheduled wallet collection is implemented separately and always uses the
existing Phase 5 payment posting service; see
[`wallet-debit-engine.md`](./wallet-debit-engine.md).
