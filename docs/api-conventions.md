# API conventions and authentication

- Prefix endpoints with `/api/v1/` and keep them inside the `v1` URL namespace.
- Use Django REST Framework JSON request and response bodies.
- Scope school-owned list and detail queries to the authenticated user's
  validated active-school membership. Never trust a client-supplied school ID
  without checking the corresponding membership.
- Return structured 4xx responses for invalid or unauthorized requests.
- School-owned API resources resolve their tenant from the authenticated
  active-school membership. List endpoints support optional `limit` and
  `offset` pagination without changing the existing unpaginated response when
  `limit` is omitted.
- Restrict browser origins with `CORS_ALLOWED_ORIGINS`; credentialed browser
  requests are enabled for the configured origins.
- `GET /api/v1/health/` returns
  `{"status":"healthy","service":"ScholVault API"}`.

## Browser session and CSRF

The browser never receives an access or refresh token in JSON. Successful
login, invitation acceptance, and refresh responses set:

- `scholvault_access`: HttpOnly access cookie, path `/`.
- `scholvault_refresh`: HttpOnly refresh cookie, path `/api/v1/auth/`.
- `scholvault_active_school`: HttpOnly school-context cookie, path `/api/v1/`.

Cookie names, lifetime, domain, `Secure`, and `SameSite` are configurable with
the `JWT_*` environment variables. `Secure` defaults on outside debug mode.
Refresh tokens rotate and old refresh tokens are blacklisted. The access token
defaults to five minutes; the refresh token defaults to seven days.

Before a browser request that changes state, fetch
`GET /api/v1/auth/csrf/` and send its `csrfToken` value as `X-CSRFToken`.
`POST /login/`, `/logout/`, and `/refresh/` enforce CSRF even when the caller
is not yet authenticated. Cookie-authenticated unsafe requests also require
CSRF. Do not copy tokens into `localStorage`, `sessionStorage`, or JavaScript
readable cookies.

## Authentication endpoints

| Method | URL | Authentication / permission | Purpose |
| --- | --- | --- | --- |
| GET | `/api/v1/auth/csrf/` | Public | Set the CSRF cookie and return a masked CSRF token. |
| POST | `/api/v1/auth/register/parent/` | Public; requires a valid school-issued reference | Create a parent account and approved link to the invited student. |
| POST | `/api/v1/auth/login/` | Public; CSRF and rate limited | Validate email/password and issue cookies. Unknown email and incorrect password use the same response. |
| POST | `/api/v1/auth/logout/` | Public; CSRF protected | Blacklist the refresh cookie when valid, then clear session cookies. |
| POST | `/api/v1/auth/refresh/` | Refresh cookie; CSRF protected | Rotate refresh token and issue a new access cookie. No token is returned in JSON. |
| POST | `/api/v1/auth/verify-email/` | Public; single-use token | Verify the email address. |
| POST | `/api/v1/auth/resend-verification/` | Public; rate limited | Send another verification email without disclosing whether an account exists. |
| POST | `/api/v1/auth/password/reset/` | Public; rate limited | Send reset instructions if an active account exists; always return a generic message. |
| POST | `/api/v1/auth/password/reset/confirm/` | Public; single-use, time-limited reset token | Set a new password and blacklist outstanding refresh sessions. |
| POST | `/api/v1/auth/password/change/` | Authenticated; CSRF protected | Change the current password and invalidate refresh sessions. |
| GET, PATCH | `/api/v1/auth/me/` | Authenticated | Read or update the user's name, phone, and profile image. Email, roles, permissions, verification, status, and memberships are read-only. |
| GET | `/api/v1/auth/me/memberships/` | Authenticated | List the caller's active memberships. |
| POST | `/api/v1/auth/me/active-school/` | Authenticated | Select a school only if the caller has an active membership there; platform superusers may select any school. |
| GET | `/api/v1/auth/school-memberships/` | School administrator in the active school | List school memberships for authorized management. |
| POST | `/api/v1/auth/memberships/{membership_id}/revoke/` | School administrator in the active school | Revoke a membership. School administrators cannot revoke administrator roles or their own access; a school must retain an administrator. |
| POST | `/api/v1/auth/invitations/staff/` | School administrator in the active school | Invite a staff member as `SCHOOL_ADMIN`, `SCHOOL_ACCOUNTANT`, or `TEACHER`. |
| POST | `/api/v1/auth/invitations/parent/` | School administrator in the active school | Issue a parent registration reference for a student in that school. |
| POST | `/api/v1/auth/invitations/accept/` | Public invitation token; existing users must sign in as the invited address | Accept a staff invitation. New users provide their name and password. |
| POST | `/api/v1/auth/invitations/{staff|parent}/{invitation_id}/cancel/` | School administrator in the active school | Cancel a pending invitation. |
| POST | `/api/v1/auth/users/{user_id}/suspend/` | Platform superuser | Suspend an account and blacklist its refresh sessions. |
| POST | `/api/v1/auth/users/{user_id}/reactivate/` | Platform superuser | Reactivate an account. |
| POST | `/api/v1/auth/schools/{school_id}/suspend/` | Platform superuser | Suspend a school. |
| POST | `/api/v1/auth/schools/{school_id}/reactivate/` | Platform superuser | Reactivate a school. |

### Request examples

Parent registration:

```json
{
  "first_name": "Amina",
  "last_name": "Example",
  "email": "amina@example.test",
  "phone_number": "+2348012345678",
  "password": "a-unique-password-of-at-least-12-characters",
  "password_confirm": "a-unique-password-of-at-least-12-characters",
  "reference": "<school-issued-one-time-reference>"
}
```

Staff invitation (the active school is resolved from the authenticated user's
validated membership, not from this request body):

```json
{
  "email": "teacher@example.test",
  "role": "TEACHER"
}
```

Login:

```json
{
  "email": "amina@example.test",
  "password": "the-account-password"
}
```

Successful login returns a basic user object and permitted memberships, then
sets the HttpOnly cookies. It does not return credentials:

```json
{
  "user": {
    "id": "<uuid>",
    "first_name": "Amina",
    "last_name": "Example",
    "email": "amina@example.test",
    "phone_number": "+2348012345678",
    "email_verified": true,
    "is_active": true,
    "is_superuser": false
  },
  "memberships": [
    {
      "id": "<uuid>",
      "school": "<uuid>",
      "school_name": "Example School",
      "role": "PARENT",
      "is_active": true
    }
  ],
  "active_school": {"id": "<uuid>"}
}
```

Password reset confirmation:

```json
{
  "uid": "<email-link-user-id>",
  "token": "<time-limited-reset-token>",
  "new_password": "a-different-unique-password-of-at-least-12-characters",
  "password_confirm": "a-different-unique-password-of-at-least-12-characters"
}
```

Active-school selection:

```json
{"school_id": "<uuid-from-the-callers-memberships>"}
```

Teacher assignment (school administrators only):

```json
{
  "class_id": "<class-uuid-in-active-school>",
  "teacher_id": "<active-teacher-membership-user-uuid>"
}
```

Use `POST /api/v1/academics/teacher-assignments/assign/`; the caller's active
school is authoritative.

## Errors and authorization

- Validation errors return `400`; invalid login credentials and invalid or
  expired refresh credentials return `401`; missing permissions or invalid
  school context return `403`; records outside the active tenant return `404`.
- Login failures do not reveal whether the email address exists. Password
  recovery and verification resend use generic responses for the same reason.
- Anonymous login, registration, password-reset, and email endpoints are
  throttled through the Redis-backed Django cache. Defaults are 5 logins per
  minute, 5 registrations per hour, 3 password-reset requests per hour, and 3
  verification resends per hour per client IP.
- Passwords use Django's configured password validators and password hashing.
  The most recent five old hashes are checked to prevent reuse.
- Parent access is limited to the parent's linked students and invoices.
  Teacher access is limited to assigned classes and their students. Finance
  views require administrator or accountant membership. Every school query is
  scoped by the validated active school.
- Global superuser accounts are created through Django's controlled
  `createsuperuser` management command; public superuser registration does not
  exist.

The development email backend writes messages to the ignored
`backend/dev-emails/` directory. Production should configure an SMTP backend,
HTTPS, explicit trusted origins, and secure cookie settings.

## School-management APIs

Phase 4 API routes, payload requirements, lifecycle rules, frontend routes,
and payment-placeholder limitations are documented in
[phase-4-school-management.md](./phase-4-school-management.md). The principal
resource families are `/schools/`, `/students/`, `/parents/`, `/academics/`,
`/fees/`, `/invoices/`, and `/payments/allocations/`. Financial and
administrator write operations require the appropriate active-school role;
parent reads are restricted to linked students and invoices.

### Platform dashboard

`GET /api/v1/schools/platform-overview/` is restricted to authenticated
Django platform superusers (`is_superuser=True`); a school-level
`SUPER_ADMIN` membership alone does not grant access. It returns counts of
schools by account status and a paginated, searchable directory containing
only school name, code, location, status, and creation time. Optional
`limit`/`offset` parameters use the standard limit-offset convention; `search`
matches school name, code, city, or state, and optional `status` filters the
directory by account status. The summary counts are platform-wide and are
unaffected by search or status filters.

This school-registry endpoint intentionally excludes student and ledger
records, school contact details, and street addresses. The platform payments
endpoint below exposes verified Paystack deposit aggregates and stored webhook
processing state. Provider uptime, settlement batches, and KYC reviews are not
available as platform data.

`POST /api/v1/schools/` is also restricted to platform superusers. It accepts a
school name and unique code, with optional email, phone, street address, city,
state, and country fields. The code is normalized to uppercase. Provisioning
uses the existing school service to create the active tenant, default
NGN/Africa-Lagos settings, and an audit record. The response contains only the
school-directory summary fields; it does not create or invite a school
administrator. Staff invitations remain a separate active-school operation.

### Platform payment gateway overview

`GET /api/v1/payments/platform-overview/` is restricted to authenticated
Django platform superusers. It reports verified Paystack wallet deposits from
the preceding 24 hours, webhook event processing counts, sandbox credential
configuration state, and a paginated webhook-event directory. Optional
`limit`/`offset` parameters use limit-offset pagination; `search` matches the
event key, provider, event type, payment reference, or related school name;
`status` accepts `RECEIVED`, `PROCESSED`, or `REJECTED`.

The endpoint never returns provider credentials, raw webhook payloads, or
personal payment data. The deposit aggregate includes only `SUCCESSFUL`
Paystack intents with a backend verification timestamp. Webhook processing
rate is computed from stored events; provider uptime and API latency are not
measured. Providus virtual accounts and NIBSS settlement are not integrated.
This endpoint does not ping providers, retry webhooks, configure integrations,
or create settlement batches.

There is no cross-school payout-batch workflow or school KYC data model yet.
The super-admin settlement and compliance routes therefore show explicit
unavailable states and disable release, review, and export actions until their
backend workflows and permissions exist.
