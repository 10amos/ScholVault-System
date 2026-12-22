# Financial reporting

**Status: IMPLEMENTED WITH LIMITS.**

Admin and accountant finance portals provide an overview and report pages.
The active-school APIs are `GET /api/v1/finance/overview/`,
`GET /api/v1/finance/reports/{type}/`, and
`GET /api/v1/finance/reports/{type}/export/`. Supported report types are:
transactions, daily, monthly, deposits, wallet liabilities, invoice payments,
refunds, outstanding invoices, reconciliation, provider fees, and school
settlement ledger activity.

Available filters include date range, academic session, term, parent, student,
fee category, transaction type, status, and provider where the report's
underlying records support them. All queries are scoped to the active school.
CSV exports are audited as `finance.export`, escape spreadsheet formula
values, and both API report results and exports are capped at 10,000 rows.
Narrow filters when the cap is reached. Exports are CSV; Excel and financial
statement PDFs are not implemented.

Metrics distinguish deposits, wallet liabilities, invoice allocations,
refunds, provider charges, and settlement-payable balances. Wallet and
settlement liabilities are ledger snapshots, and settlement-payable journal
entries do not establish that funds were actually settled to a school.
Provider fees are reported only when posted as `PAYMENT_CHARGE` journals.
Actual provider settlement totals, verified net collections, and independent
provider reconciliation are not available without verified settlement data.
