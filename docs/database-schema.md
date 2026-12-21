# ScholVault database schema

Phase 2 establishes the relational foundation for the school's academic and fee
management domains. It deliberately does not implement login flows, wallet
processing, payment-provider integrations, or scheduled tuition deductions.

## Entities and relationships

- **School** is the tenant root. A school has one `SchoolSettings` row, which
  stores its currency, timezone, payment grace period, and notification
  preferences.
- **User** is the global email-authenticated identity. `SchoolMembership`
  associates a user with a school and a role; users can hold memberships in
  multiple schools and different roles in each.
- **Parent** is a school's profile for a user. A parent can be linked to
  multiple **Students** through `ParentStudentRelationship`; each relationship
  records the guardian type, primary-contact flag, and notification preference.
- **AcademicSession** and **Term** form a school-owned academic calendar.
  **Class** is school-owned and reused by enrollments and fee configurations.
  `StudentEnrollment` preserves a student's class history per session.
- **FeeCategory** is a school's named fee type. **FeeStructure** assigns a
  Decimal amount to a category, class, term, and academic session, with an
  effective date range. A revision closes the previous range and creates a new
  structure so prior prices remain available.
- **Invoice** belongs to a school, student, parent, academic session, and term.
  `InvoiceItem` stores a price snapshot and quantity, independent of later fee
  structure revisions.
- **InvoicePaymentAllocation** records verified amounts allocated to an
  invoice. It is an accounting record only; it does not initiate or verify a
  gateway or wallet payment.
- **AuditLog** records school-scoped administrative and financial changes,
  including the actor, entity identifier, JSON before/after values, and
  request metadata when available.

## Entity relationship diagram

```mermaid
erDiagram
    SCHOOL ||--|| SCHOOL_SETTINGS : configures
    SCHOOL ||--o{ SCHOOL_MEMBERSHIP : grants
    USER ||--o{ SCHOOL_MEMBERSHIP : joins
    SCHOOL ||--o{ PARENT : scopes
    USER ||--o{ PARENT : has_profiles
    SCHOOL ||--o{ STUDENT : enrolls
    PARENT ||--o{ PARENT_STUDENT_RELATIONSHIP : linked_as
    STUDENT ||--o{ PARENT_STUDENT_RELATIONSHIP : linked_to
    SCHOOL ||--o{ ACADEMIC_SESSION : schedules
    ACADEMIC_SESSION ||--o{ TERM : contains
    SCHOOL ||--o{ ACADEMIC_CLASS : defines
    STUDENT ||--o{ STUDENT_ENROLLMENT : history
    ACADEMIC_SESSION ||--o{ STUDENT_ENROLLMENT : records
    ACADEMIC_CLASS ||--o{ STUDENT_ENROLLMENT : places
    SCHOOL ||--o{ FEE_CATEGORY : defines
    FEE_CATEGORY ||--o{ FEE_STRUCTURE : priced_as
    ACADEMIC_SESSION ||--o{ FEE_STRUCTURE : applies_to
    TERM ||--o{ FEE_STRUCTURE : applies_to
    ACADEMIC_CLASS ||--o{ FEE_STRUCTURE : prices_for
    SCHOOL ||--o{ INVOICE : issues
    STUDENT ||--o{ INVOICE : billed
    PARENT ||--o{ INVOICE : receives
    TERM ||--o{ INVOICE : covers
    INVOICE ||--|{ INVOICE_ITEM : contains
    FEE_CATEGORY ||--o{ INVOICE_ITEM : categorized
    INVOICE ||--o{ PAYMENT_ALLOCATION : allocated
    SCHOOL ||--o{ AUDIT_LOG : records
    USER o|--o{ AUDIT_LOG : acts
```

## Foreign-key dependencies

1. `School` has no domain-model dependencies.
2. `User` depends on Django's auth permission/group tables. `SchoolSettings`
   and `SchoolMembership` depend on `School`.
3. Students, parents, academic calendars, and classes depend on `School`.
4. Parent-student relationships depend on both `Parent` and `Student`.
   Enrollments depend on `Student`, `AcademicSession`, and `Class`.
5. Fee structures depend on `FeeCategory`, `AcademicSession`, `Term`, and
   `Class`.
6. Invoices depend on `Student`, `Parent`, `AcademicSession`, and `Term`;
   invoice items depend on invoices and fee categories; payment allocations
   depend on invoices.
7. Audit records depend on the tenant and optionally the acting user. The
   custom user transition updates Django Admin's user foreign key to point at
   `accounts.User`.

All business entities use UUID primary keys and created/updated timestamps.
`User` is global and intentionally does not carry a school foreign key.
`SchoolMembership` provides the school-specific role relationship.

## Tenant isolation

- Every school-owned row has a direct non-null school foreign key, except
  `SchoolSettings`, whose one-to-one school foreign key is its tenant key.
- `SchoolScopedQuerySet.for_school()` and `.for_user()` provide explicit
  queryset scopes. The read-only API viewsets use `.for_user()` and deny
  unauthenticated or non-member requests; detail lookups are scoped too.
- Service methods validate the actor's membership and role for administrative
  operations. Model `clean()` methods provide an additional application-level
  check when called.
- PostgreSQL triggers reject cross-school references among terms, enrollments,
  parent-student links, fee structures, invoices, invoice items, and payment
  allocations. They also validate session/term and parent/student
  relationships where relevant.
- The database does not enable row-level security. New API/query paths must
  always apply tenant-scoped querysets and must not rely on client-supplied
  school filters.

## Constraints and indexes

- Unique constraints scope admission numbers, membership roles, parent
  profiles, parent-student links, session and term names, classes, fee
  categories, fee configurations, invoice numbers, and payment references to
  their applicable school or period.
- Partial unique constraints allow at most one current academic session per
  school, one active enrollment per student, and one primary parent contact per
  student.
- PostgreSQL exclusion constraints prevent overlapping academic sessions,
  terms in a session, and effective periods for the same fee scope. The
  migrations install `btree_gist` before creating those constraints.
- Check constraints validate date ranges, positive enrollment/line-item
  quantities, non-negative financial values, invoice totals and balances, and
  valid allocation amounts.
- Composite indexes support school/status lookups, student and parent invoice
  histories, session enrollment lists, fee lookups, and audit history queries.

## Financial data and immutability

- Money is stored in fixed-precision `DecimalField(max_digits=12,
  decimal_places=2)` columns. Service methods reject Python floats and perform
  rounding to cents with `Decimal`.
- Invoice item database triggers recompute the invoice subtotal, total, and
  balance while the invoice is a draft. Issued invoice details and their items
  cannot be edited or deleted; cancellation is an explicit status change.
- Payment-allocation triggers prevent allocations to drafts/cancelled invoices,
  reject overpayment, and recompute paid amount, balance, and payment status.
  Allocation rows are immutable.
- Invoice totals and paid amounts are checked against the sum of their items
  and allocations by database triggers as well as model/service validations.
- Audit rows are append-only at the database and Django Admin levels. Changes
  to audit history require a deliberate, privileged database migration rather
  than an ordinary application endpoint.

## Time handling

Django uses `USE_TZ=True`, so timestamps are stored as timezone-aware UTC
instants. `Africa/Lagos` is the project timezone for display and scheduled
application work. Schools may store their own IANA timezone in settings for
future school-specific presentation.
