# Fee collection policies

## Status

**Checkpoint 6.1: IMPLEMENTED AND TESTED.** Policies configure eligible
collection windows and terms. Creating, scheduling, or activating a policy
does not create a payment plan, record parent consent, or initiate a debit.

## Model and rules

`FeeCollectionPolicy` is school-scoped and stores its name and description,
academic session, term, fee category, optional applicable classes, collection
window, first collection date, frequency, partial/installment flags, retry
settings, notification preference, status, and creator.

Supported frequencies are `ONE_TIME`, `WEEKLY`, `MONTHLY`, `TERMLY`, and
`CUSTOM`. Statuses are `DRAFT`, `SCHEDULED`, `ACTIVE`, `PAUSED`, `COMPLETED`,
and `CANCELLED`. The first collection date must be within the collection
window; the window must fit inside the selected term; term and academic
session must match. Retry attempts and retry intervals are bounded.

Only active-school finance staff (school administrators and accountants) can
read or manage policies. Policy creation and changes are audited. Settings
can be edited only while `DRAFT`; scheduled configuration is retained as
history and can be paused or resumed. Policies are not deleted.

## API

- `GET /api/v1/collections/` and `GET /api/v1/collections/{id}/`
- `POST /api/v1/collections/` creates a `DRAFT` policy.
- `PATCH /api/v1/collections/{id}/` edits draft fields or makes an allowed
  status transition.
- `POST /api/v1/collections/{id}/pause/`
- `POST /api/v1/collections/{id}/resume/`

List responses support the shared optional limit/offset pagination. All
foreign-key and class selections are restricted to the active school.

## Database and validation

The policy and optional class join table are managed by the
`collections` app. Django migrations are generated from
`apps.collections.models`. Policy creation does not update invoices or their
historical amounts. Payment plans and explicit parent authorization are
separate later Phase 6 checkpoints.

Run the policy tests with:

```sh
docker compose exec backend python manage.py test apps.collections
```
