# Payment reconciliation

**Status: PARTIALLY IMPLEMENTED.**

Finance staff can submit provider statement rows to
`POST /api/v1/finance/reconciliation/run/`. The matching service checks
provider reference, amount, currency, status, duplicate rows, missing internal
records, and successful intents without posted deposit journals. Runs and
items are school-scoped and immutable. Statement rows are operator-supplied
evidence; the endpoint does not fetch or independently verify Paystack data.

List runs at `GET /api/v1/finance/reconciliation/`, inspect a run at
`GET /api/v1/finance/reconciliation/{id}/items/`, and resolve or ignore an
item at `POST /api/v1/finance/reconciliation/items/{id}/resolve/`. A required
resolution note and actor are recorded in the audit log. Reconciliation never
changes posted journals.

Celery Beat schedules pending payment-intent verification every 15 minutes.
Daily checks log successful intents with no posted deposit journal and count
failed/abandoned intents. They do not retrieve provider settlement reports,
create financial postings, or replace human exception resolution. Provider
transaction/report API access and product eligibility must be confirmed
before adding automated provider retrieval or claiming settlement
reconciliation.
