# Phase 6 automated collections

## Current delivery status

This is an incremental implementation; Phase 6 is **not complete**.

| Checkpoint | Status |
| --- | --- |
| 6.1 Fee collection configuration | IMPLEMENTED AND TESTED |
| 6.2 Parent payment plans and instalments | IMPLEMENTED AND TESTED |
| 6.3 Explicit parent authorization | IMPLEMENTED AND TESTED |
| 6.4 Wallet debit engine | IMPLEMENTED AND TESTED |
| 6.5 Invoice allocation links | IMPLEMENTED AND TESTED |
| 6.6 Configured retries | PARTIALLY IMPLEMENTED: failed attempts are recorded; bounded retry execution is pending |
| 6.7 Celery scheduler | IMPLEMENTED AND TESTED |
| 6.8 Parent payment dashboards | IMPLEMENTED AND TESTED |
| 6.9 School/accountant dashboards | IMPLEMENTED AND TESTED |
| 6.10 Receipts and notification delivery records | PARTIALLY IMPLEMENTED: existing receipts and async email are reused; delivery outbox/deduplication is pending |
| 6.11 Full security and end-to-end testing | PARTIALLY IMPLEMENTED: PostgreSQL debit concurrency coverage exists; broader acceptance coverage is pending |

## Financial design

Fee policies are school-scoped configuration, not consent. Payment plans
snapshot the outstanding invoice balance when created. Plans remain pending
until the parent explicitly confirms the current authorization terms. A
withdrawn authorization is retained as history and blocks future execution.

Scheduled wallet payments use the established Phase 5 wallet-to-invoice
posting service. Wallet balances are derived from the ledger; no separate
wallet debit or ledger path exists. Allocation, wallet journal, invoice
balance, instalment, plan, wallet-payment record, and successful collection
attempt commit together.

`CollectionAttempt` stores each execution and is protected by PostgreSQL
uniqueness constraints for per-school idempotency and per-plan instalment
attempt numbering. Concurrency tests exercise separate PostgreSQL database
connections. No wallet production or Paystack live-payment behavior was
introduced.

## Remaining work before enabling automation

- Implement Celery tasks, due schedule discovery, bounded retry processing,
  stale-processing recovery, and task monitoring.
- Add authorization-aware retry and notification deduplication/delivery
  tracking.
- Add parent, school administrator, and accountant collection interfaces and
  read APIs/reports.
- Complete receipt improvements and acceptance, failure, timezone, and
  end-to-end tests.
- Run the broader Phase 1–5 regression suite and operational review before
  enabling scheduled deductions.

Related implementation details:

- [Fee collection policies](./fee-collection-policies.md)
- [Parent payment plans](./payment-plans.md)
- [Parent payment authorization](./parent-payment-authorization.md)
- [Wallet debit engine](./wallet-debit-engine.md)
- [Invoice payment allocation](./invoice-payment-allocation.md)
