# Development setup

See the root [README](../README.md) for prerequisites, environment setup, service commands, and test commands.

1. Install Docker Desktop and start it.
2. Copy `.env.example` to `.env`; replace the Django secret and local database password.
3. Run `docker compose up --build`.
4. Run `docker compose exec backend python manage.py prepare_legacy_auth_transition`
   before migration when upgrading a Phase 1 database. It only removes the
   empty legacy admin-log table/history and aborts if the legacy user or log
   table contains records; on a fresh database it is a no-op.
5. Apply migrations with `docker compose exec backend python manage.py migrate`.
6. Visit `http://localhost:3000` and `http://localhost:8000/api/v1/health/`.
7. Create a platform administrator with
   `docker compose exec backend python manage.py createsuperuser`.

The Compose services bind-mount source code for reloads. PostgreSQL and Redis data survive `docker compose down`; `docker compose down --volumes` removes both data volumes.

Verification, invitation, and password-reset emails use Django's file-based
development backend and are written under `backend/dev-emails/`. Inspect the
latest message to follow its link. Production must configure a transactional
email provider, HTTPS, trusted CORS/CSRF origins, and secure cookies. See
[API conventions](./api-conventions.md) for the session and endpoint details.
