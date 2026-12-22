# Phase 5 financial work status

**Phase 5 is not complete, and live payment processing remains disabled.**
The existing wallet, immutable ledger, and Paystack sandbox foundation remains
in place. This iteration adds manual-statement reconciliation, finance
reporting, and restricted journal adjustments; it does not claim independent
provider verification, actual settlement reporting, or production readiness.

## Status by requirement

| Requirement | Status | Evidence / limitation |
| --- | --- | --- |
| Wallet, immutable ledger, and verified Paystack sandbox deposits | IMPLEMENTED AND TESTED | Existing services remain in place; full Django suite passes. |
| Wallet-funded invoice payments and invoice receipts | IMPLEMENTED AND TESTED | Atomic payment, immutable allocation link, parent interface, receipt PDF, and focused tests. |
| Wallet-invoice refund request and approval | IMPLEMENTED AND TESTED | Parent request, staff approval/rejection/processing, audit records, and refund journal. |
| Provider deposit refunds | BLOCKED BY EXTERNAL DEPENDENCY | Paystack support and eligibility for this funds flow are unverified; processing is intentionally rejected. |
| Refunds for manually allocated payments | NOT IMPLEMENTED | These allocations have no associated source journal; a balanced accounting and custody flow must be defined first. |
| General financial adjustments | IMPLEMENTED WITH RESTRICTIONS | School administrators can post idempotent balanced adjustments between school-owned non-wallet accounts. Wallet accounts cannot be adjusted. |
| Journal reversals | IMPLEMENTED WITH RESTRICTIONS | Finance staff can reverse adjustment journals idempotently. Payment, refund, charge, and settlement journals are rejected and require dedicated workflows. |
| Statement reconciliation and exception resolution | PARTIALLY IMPLEMENTED | Finance staff can import statement rows, match them against internal payment intents, review exceptions, and audit resolutions. No provider transaction retrieval is assumed. |
| Scheduled payment checks | PARTIALLY IMPLEMENTED | Celery verifies pending deposits every 15 minutes; daily tasks log uncredited successful intents and count failed/abandoned intents. These are not provider settlement reconciliation. |
| Finance dashboards, reports, exports, and export audit trail | IMPLEMENTED WITH LIMITS | Tenant-scoped admin/accountant pages, 11 report types, CSV exports, and audited downloads. Each report/export is limited to 10,000 rows. |
| Dedicated virtual bank accounts | BLOCKED BY EXTERNAL DEPENDENCY | Dedicated-account support and business eligibility remain unverified; no provider endpoint or substitute is assumed. |
| Production custody, legal/compliance approvals, and live-payment readiness | NOT IMPLEMENTED | Requires provider confirmation and qualified Nigerian legal/compliance review. |

## Reconciliation boundaries

Reconciliation compares finance-staff-supplied statement rows with local
payment intents and posted deposit journals. Imported rows are evidence
provided by the operator; ScholVault does not fetch or independently verify
them with Paystack. Matching never edits posted journals. Staff can resolve or
ignore exceptions with a required note and audit record.

The scheduled uncredited-deposit task logs successful intents lacking posted
journals; it does not create postings or resolve exceptions. The failed /
abandoned task is a count-and-log review, not a provider status recheck. Actual
provider settlement reconciliation remains blocked on verified provider
reporting access and eligibility.

## Reporting boundaries

Reports derive their figures from posted ledger journals, wallet ledger
balances, invoice allocations, refunds, payment intents, reconciliation items,
and settlement-payable ledger entries. Wallet and settlement liabilities are
ledger snapshots; settlement-payable entries are not proof that a school was
paid. Provider fees are shown only when represented by posted
`PAYMENT_CHARGE` journals. Report exports are CSV only, are school-scoped, and
create `finance.export` audit entries. Narrow filters when a report exceeds the
10,000-row cap.

## APIs and portal routes

All API paths are under `/api/v1`.

| Method and path | Access | Purpose |
| --- | --- | --- |
| `POST /finance/reconciliation/run/` | Financial staff | Import statement rows and match them against internal records. |
| `GET /finance/reconciliation/` and `GET /finance/reconciliation/{id}/items/` | Financial staff | List reconciliation runs and their items. |
| `POST /finance/reconciliation/items/{id}/resolve/` | Financial staff | Resolve or ignore an exception with an audit note. |
| `GET /finance/overview/` | Financial staff | Read active-school finance metrics. |
| `GET /finance/reports/{type}/` | Financial staff | Read one of the supported finance reports (up to 10,000 rows). |
| `GET /finance/reports/{type}/export/` | Financial staff | Download an audited CSV export (up to 10,000 rows). |
| `GET /finance/adjustments/` | School administrator | List this school's non-wallet ledger accounts. |
| `POST /finance/adjustments/` | School administrator | Post an idempotent balanced adjustment; requires `Idempotency-Key`. |
| `POST /finance/journals/{id}/reverse/` | Financial staff | Reverse an adjustment journal; requires `Idempotency-Key`. |

The finance pages are available at `/admin/finance` and
`/accountant/finance`, with report, transaction, and reconciliation pages
where applicable.

## Validation performed

- Full Django suite: 76 tests passed, including PostgreSQL-backed financial
  concurrency tests.
- Finance, reconciliation, and Paystack gate focused tests passed.
- Repository-wide Ruff and Black checks passed.
- Django system check and migration dry-run passed; no model changes are
  pending.
- Frontend lint, TypeScript checks, 3 frontend tests, and production build
  passed.
- Live Paystack keys remain blocked by configuration; no live payment or
  provider refund call was made.

## Remaining production blockers

Do not enable live payment processing. Confirm provider product eligibility,
refund support, custody and settlement arrangements, legal entity receiving
funds, school settlement and chargeback procedures, applicable Nigerian
financial regulation and data-protection obligations, production monitoring,
and security/TLS settings with qualified advisers. See
[`production-readiness.md`](./production-readiness.md).
