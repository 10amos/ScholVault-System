# Financial production readiness

Live payment processing is not enabled or approved by these changes. Before
production, obtain and document:

1. Provider eligibility for the actual legal entity and funds flow.
2. The approved funds custody arrangement and legal entity receiving funds.
3. School settlement terms, settlement timing, fee handling, and refund
   liability after settlement.
4. Provider-supported refund APIs, verification, and dispute procedures.
5. Review of Nigerian financial/payment regulation and data-protection
   obligations by qualified advisers.
6. Chargeback, refund, complaint, and incident-response procedures.
7. Production TLS enforcement, secure cookies, secrets management, rate
   limits, monitoring, alerting, backup/restore, and access review.
8. Reconciliation and settlement reporting with auditable exception handling.

The development `check --deploy` command currently warns that DEBUG is enabled
and HTTPS redirect, HSTS, and secure cookie settings are not enabled. These are
development defaults and must be addressed in the production deployment
configuration; do not enable HSTS blindly before confirming the full site is
HTTPS-only.

Paystack documentation and eligibility for dedicated accounts and provider
refunds were not confirmed. No live transaction path or virtual-account path
should be enabled until provider and compliance reviews are complete.
