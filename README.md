# ScholVault

ScholVault is a multi-school fee management and payment automation platform. This repository contains the Dockerized development foundation, Phase 2's relational schema and tenant safeguards, Phase 3's cookie-based authentication and authorization, Phase 4's school management and invoicing workflows, and an incremental Phase 5 wallet ledger and Paystack sandbox deposit flow. Refunds, reconciliation, virtual accounts, automated tuition deductions, and live payment processing are not implemented.

## Technology

- **Frontend:** Next.js App Router, React, strict TypeScript, Tailwind CSS, ESLint, Prettier, Vitest
- **Backend:** Python 3.13, Django, Django REST Framework, `django-environ`, `django-cors-headers`, Psycopg 3
- **Data and jobs:** PostgreSQL, Redis, Celery worker and Celery Beat
- **Development:** Docker Compose, pytest, Black, Ruff

## Project layout

```text
frontend/                 Next.js application and API client
  src/app/                 Routes and portal layouts
  src/components/          Shared UI components
  src/features/            Feature-specific UI
  src/hooks/               Shared React hooks
  src/lib/                 Shared configuration and helpers
  src/services/            API service layer
  src/types/               Shared frontend types
  src/utils/               Small reusable utilities
backend/
  config/                  Django settings, URL routing, and Celery app
  apps/                    Modular Django domain apps, authentication, and tenant utilities
  requirements/            Python runtime and development dependencies
infrastructure/            Local development support
docs/                      Architecture and development guides
docker-compose.yml         Local multi-service environment
```

## Prerequisites

- Docker Desktop with Docker Compose v2
- Git
- Node.js 22+ and npm (only when running the frontend outside Docker)
- Python 3.13+ (only when running the backend outside Docker)

## Configure and start

1. Generate a local root environment file with fresh development-only secrets:

   ```powershell
   .\infrastructure\scripts\initialize-env.ps1
   ```

   To create it manually instead, copy `.env.example` to `.env`, generate a Django secret with `python -c "import secrets; print(secrets.token_urlsafe(50))"`, and choose a local-only `POSTGRES_PASSWORD`. Never commit `.env` or use development credentials in production.
2. Start the stack:

   ```sh
   docker compose up --build
   ```
3. Open <http://localhost:3000> for the frontend and <http://localhost:8000/api/v1/health/> for the API.

The first run installs dependencies in the images and creates persistent PostgreSQL and Redis data volumes. Django starts once PostgreSQL and Redis pass their health checks. Before migrating an existing Phase 1 database, run the safe compatibility check below; it only resets Django's empty legacy admin-log table and migration records when both the legacy user and log tables contain no data. It aborts without changing anything if either table is populated. On a fresh database it is a no-op.

```sh
docker compose exec backend python manage.py prepare_legacy_auth_transition
docker compose exec backend python manage.py migrate
```

The transition retains the existing PostgreSQL volume and built-in Django auth tables. A populated legacy auth database needs a separately reviewed user-data migration before changing `AUTH_USER_MODEL`.

The local development email backend writes verification, invitation, and
password-reset messages under `backend/dev-emails/` (ignored by Git). Inspect
those files to follow a development email link. Create a platform
superuser only through Django's management command:

```sh
docker compose exec backend python manage.py createsuperuser
```

For production delivery, set `EMAIL_PROVIDER=RESEND`, `RESEND_API_KEY`, and
`DEFAULT_FROM_EMAIL` to an address on a domain verified with Resend. The
backend connects to Resend over SMTP; keep the API key only in the backend
environment, never in a `NEXT_PUBLIC_*` variable. Set
`CONTACT_INQUIRY_RECIPIENT` to the inbox that should receive website enquiries.
The contact endpoint is limited by `CONTACT_EMAIL_THROTTLE_RATE` (5 requests
per hour by default). Restart the backend and Celery services after changing
email environment settings.

Public registration is limited to invited parents; school staff accounts are
created through school-issued invitations. In production, configure a
transactional email provider, HTTPS, trusted CORS/CSRF origins, and secure
cookies before accepting real traffic.

## Common commands

```sh
docker compose up --build                                      # Build and start services
docker compose down                                             # Stop services; retain data
docker compose down --volumes                                   # Stop and remove local data volumes
docker compose logs -f                                          # Follow all service logs
docker compose logs -f backend celery-worker celery-beat        # Follow API and worker logs
docker compose exec backend python manage.py migrate           # Apply migrations
docker compose exec backend python manage.py makemigrations --check --dry-run # Check model/migration state
docker compose exec backend python manage.py createsuperuser    # Create an admin user
docker compose exec backend python manage.py test               # Run Django tests
docker compose exec backend pytest                              # Run pytest tests
docker compose exec backend ruff check .                        # Lint Python
docker compose exec backend black --check .                     # Check Python formatting
docker compose exec frontend npm run lint                       # Lint frontend
docker compose exec frontend npm run typecheck                  # Check TypeScript
docker compose exec frontend npm test                           # Run frontend tests
docker compose exec frontend npm run build                      # Build frontend
docker compose exec redis redis-cli ping                        # Verify Redis (expects PONG)
docker compose exec celery-worker celery -A config inspect ping # Inspect Celery workers
```

PostgreSQL and Redis are available on local ports `5432` and `6379`. The frontend and backend are available on `3000` and `8000`. Only those services' development ports are published.

## Running services outside Docker

Start PostgreSQL and Redis separately, then configure the connection host values in `backend/.env` using `backend/.env.example` (use `localhost` for both services). Install Python dependencies in a virtual environment and run Django:

```sh
python -m venv .venv
# Activate .venv using the command for your shell.
pip install -r backend/requirements/development.txt
python backend/manage.py migrate
python backend/manage.py runserver
```

For the frontend, copy `frontend/.env.example` to `frontend/.env.local`, then run:

```sh
cd frontend
npm ci
npm run dev
```

Run a worker and scheduler in separate terminals with the same backend environment:

```sh
celery -A config worker --loglevel=info
celery -A config beat --loglevel=info
```

## Environment variables

The root `.env.example` supplies Docker Compose configuration; copy it to `.env`. `backend/.env.example` documents backend settings for local non-Docker execution, and `frontend/.env.example` documents the browser-visible API URL for local frontend execution.

Key settings include `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DATABASE_URL`, `REDIS_URL`, `AUTH_CACHE_URL`, `JWT_ACCESS_TOKEN_LIFETIME`, `JWT_REFRESH_TOKEN_LIFETIME`, `JWT_COOKIE_SECURE`, `JWT_COOKIE_SAMESITE`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, and `FRONTEND_URL`. Values prefixed `NEXT_PUBLIC_` are exposed to browser code and must never contain secrets.

## Phase 2 database foundation

The schema includes schools and settings, UUID-based email users and per-school
role memberships, parents and guardians, students and historical enrollments,
academic sessions/terms/classes, effective-dated fee structures, invoices and
price-snapshot line items, invoice payment allocations, and append-only audit
records. The API modules expose read-only, membership-scoped endpoints; domain
mutations are available through validated transactional service functions and
Django Admin. PostgreSQL constraints/triggers enforce cross-school references,
financial totals, fee history, and invoice/audit immutability.

See [docs/database-schema.md](./docs/database-schema.md) for relationships,
tenant isolation, constraints, indexing, and the Mermaid ER diagram.

## Phase 3 authentication and authorization

The API uses Django password hashing and SimpleJWT access/refresh tokens in
HttpOnly cookies; token values are not exposed to browser JavaScript. Refresh
rotation and blacklisting, CSRF validation, email verification, password
recovery/change, staff and parent invitations, active-school selection,
account/school status management, and append-only authentication audit events
are configured. School-owned reads require a validated active membership, and
parent and teacher access is further narrowed to linked students and assigned
classes. The frontend restores sessions and protects parent, administrator,
accountant, and teacher routes; backend permissions remain authoritative.

See [docs/api-conventions.md](./docs/api-conventions.md) for endpoint payloads,
response shapes, cookie/CSRF behavior, permissions, and development email
testing. ## Phase 4 school management

Phase 4 adds school profile/settings/dashboard APIs, student registration and
lifecycle history, parent invitations and parent-student links, academic
sessions/terms/classes, effective-dated fee configuration, invoice draft,
issue/cancel, bulk generation and PDF workflows, and immutable administrative
payment allocations. School-owned reads and writes remain scoped to the
authenticated active-school membership. Parent APIs expose only verified
relationships and assigned invoices; accountants receive financial access
without school-wide role-management permissions.

The payment allocation endpoint records manually verified payments only. It
does not itself connect to a payment provider.
See [docs/phase-4-school-management.md](./docs/phase-4-school-management.md)
for the endpoint inventory, permissions, invoice rules, frontend routes,
migrations, validation commands, and outstanding limitations.

## Phase 5 wallet and sandbox deposits

Parent wallets, a double-entry immutable ledger, parent wallet views, and a
Paystack-hosted sandbox deposit path are implemented incrementally. The
backend verifies transactions directly with Paystack before posting deposits;
signed webhooks are deduplicated and never treated as proof of payment by
themselves. See
[docs/phase-5-wallet-payments.md](./docs/phase-5-wallet-payments.md) for the
implemented endpoints, local sandbox setup, workflow, and deferred compliance
and financial modules. Do not configure live credentials or accept funds from
this development implementation.

## Tests and checks

- Backend: `docker compose exec backend python manage.py test` or `docker compose exec backend pytest`
- Migration state: `docker compose exec backend python manage.py makemigrations --check --dry-run`
- Frontend: `docker compose exec frontend npm test`, `npm run lint`, `npm run typecheck`, and `npm run build`
- API health endpoint: `GET /api/v1/health/` returns `{"status":"healthy","service":"ScholVault API"}`.

## Stop and reset

Run `docker compose down` to stop the stack without deleting data. To also remove PostgreSQL and Redis development data, run `docker compose down --volumes`. Do not use the volume-removal command if you need to preserve local data.
