# ScholVault architecture

ScholVault is a single-repository, multi-service application. The frontend and
backend are independently deployable; PostgreSQL is the source of persistent
application data, Redis carries background-job messages, and Celery runs
asynchronous and scheduled work.

## Runtime components

- **Next.js frontend (`frontend/`)** serves the App Router interface on port 3000. Parent and administration route groups have separate layouts, while shared components and a centralized service layer live outside route files. The browser calls the versioned API using `NEXT_PUBLIC_API_BASE_URL`.
- **Django API (`backend/config/`)** owns configuration, middleware, database access, versioned URL routing, and the health endpoint. Django REST Framework provides JSON API foundations. Settings load secrets and service connections from environment variables.
- **Core (`backend/apps/core/`)** provides UUID/timestamp model bases, school-scoped queryset helpers, read-only serializers, tenant permissions, and common API/admin behavior.
- **Accounts and schools** define the global email-authenticated user, per-school role memberships, school records, and school settings. Cookie-based JWT authentication, invitations, email verification, password management, active-school selection, authorization, account/school status, and authentication audit events are implemented in the accounts app. Role assignment and school administration are service-controlled.
- **Academic domain (`academics`, `students`, `parents`)** stores school calendars, classes, student enrollments, parent profiles, and parent-student links.
- **Financial configuration (`fees`)** stores fee categories and effective-dated fee structures. Revisions retain prior prices rather than overwriting them.
- **Invoices and payments** store issued invoices, price-snapshot items, and payment allocations. Database triggers maintain invoice totals and prevent edits to issued invoices; no gateway or wallet processing is included.
- **Audit (`audit`)** stores append-only school-scoped audit events. Django Admin exposes logs read-only.
- **Wallets and notifications** remain placeholders for later product phases.
- **PostgreSQL (`db`)** is the relational datastore. Compose persists its data in a named volume and waits for its readiness check before starting dependent application services.
- **Redis (`redis`)** is the Celery broker and result backend, with append-only persistence enabled in the local development service.
- **Celery worker and Beat (`celery-worker`, `celery-beat`)** share Django configuration and discover tasks from installed apps. JSON is the only accepted task/result serialization format. Beat has no scheduled business tasks configured.

## Request and job flow

The browser sends credentialed JSON requests to `/api/v1/`; authentication
tokens remain in HttpOnly cookies, and unsafe cookie-authenticated requests
require CSRF validation. Django applies CORS policy from
`CORS_ALLOWED_ORIGINS`, uses the `v1` URL namespace for DRF versioning, and
routes requests to the matching app. School-owned viewsets scope list and
detail queries to the authenticated user's validated active school. Parent
and teacher access is further limited to linked students and assigned
classes. Transactional service modules enforce roles and validate writes.
Background work can be enqueued by Django apps to Redis; workers execute
discovered tasks and Beat may publish scheduled tasks.

## Persistence and tenant boundaries

Every school-owned entity stores its tenant directly, except school settings,
which use a one-to-one school key. Cross-school relationships are checked in
model validation and by PostgreSQL triggers, so correctness does not depend on
the frontend or ordinary model-save hooks. Academic periods, fee ranges,
invoice calculations, allocation totals, issued-invoice immutability, and
audit immutability are also enforced at the database layer. Queryset scoping
is mandatory for API/admin access; PostgreSQL row-level security is not
enabled.

See [database-schema.md](./database-schema.md) for the full entity diagram and
constraint/index strategy.

## Development boundaries

- Compose publishes only the frontend, API, PostgreSQL, and Redis development ports.
- Environment files are ignored by Git; the committed `.env.example` files contain placeholders only.
- App modules own their models, serializers, views, URL routes, services, tests, and Admin configuration.
- API changes belong under `/api/v1/`; preserve compatibility by introducing a new version for breaking API changes.
- Add future domain models and migrations within their responsible app; preserve the service, tenant-scope, and audit boundaries above.
