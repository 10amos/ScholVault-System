# ScholVault UI implementation status

## Audit summary

- **Frontend:** Next.js App Router, React, TypeScript, Tailwind CSS 4 and Vitest under `frontend/src/app`, `frontend/src/features`, and `frontend/src/services`.
- **Backend:** Django REST Framework under `backend/apps`, versioned at `/api/v1/`; PostgreSQL, Celery and Redis are configured by the existing project.
- **Authentication and tenancy:** cookie-based session/CSRF client, `AuthProvider`, `ProtectedPortal`, active-school membership selection and backend role/tenant checks already exist. Backend role identifiers include `SUPER_ADMIN`, `SCHOOL_ADMIN`, `SCHOOL_ACCOUNTANT`, `TEACHER`, and `PARENT`.
- **Worktree:** the repository already contains extensive modified and untracked backend and frontend work. These changes were present before this implementation pass and are being preserved; no assumptions are made that they are committed or complete.
- **Stitch source:** the supplied export contains 87 folders with `code.html` and `screen.png`: 85 screen designs plus desktop and mobile application-shell references. The public designs share a white/navy/soft-blue palette, compact rounded cards, restrained blue accents, muted body text, and responsive layouts. The dashboard shell uses a navy sidebar, pale canvas, white cards and role-specific navigation; the mobile reference collapses navigation and stacks financial cards.

## Screen-to-route inventory

Route mapping below is the intended route for each Stitch screen. “Existing” means a route or an embedded state is present in the audited code; it does not certify full visual parity or complete interaction coverage.

| Stitch IDs and screens | Intended route/state | Audit finding |
| --- | --- | --- |
| a1 public landing; a2 contact; a3 pricing; a4 features; a5 how it works; a6 security | `/`, `/contact`, `/pricing`, `/features`, `/how-it-works`, `/security` | Routes are implemented with shared responsive public components. Contact submission uses a configured email draft only; a server-side contact endpoint remains absent. Pricing has monthly/annual presentation but no invented price values. |
| b1 sign in; b2 parent registration; b3 school access request; b4 forgot password; b5 password reset; b6 email verification; b7 account activation; b8 school workspace selection | `/login`, `/register`, `/register/school`, `/forgot-password`, `/reset-password`, `/verify-email`, `/activate-account`, `/select-school` | Login, parent registration, forgot/reset, verification, invitation acceptance and in-session school switching exist. School access request and dedicated activation/workspace routes are absent. |
| d1 platform super admin; d2 school administrator; d3 accountant; d4 parent | `/super-admin/dashboard`, `/admin/dashboard`, `/accountant/dashboard`, `/parent/dashboard` | Platform super-admins land on a school-registry overview after login and can switch to the school dashboard; other role dashboards remain role-routed. The overview links to a separate school-onboarding flow. |
| e1 loading; e2 empty dashboard; e3 access denied; e4 not found; e5 session expired; e6 network error | Shared/loading, empty, unauthorized, not-found, session-expired and network-error states | Unauthorized route and API loading/error states exist. Empty states are component-level. Branded root 404 is implemented. Standalone session-expired/network-error screens remain absent. |
| f1 configuration overview; f2 school profile; f3 edit profile; f4 preferences; f5 academic sessions; f6 terms; f7 classes/arms; f8 students; f9 add/edit student; f10 student detail; f11 parents; f12 parent/children; f13 fee categories; f14 fee structures; f15 create/edit structure | `/admin/settings`, `/admin/academics/sessions`, `/admin/academics/terms`, `/admin/academics/classes`, `/admin/students`, `/admin/students/new`, `/admin/students/[id]`, `/admin/parents`, `/admin/parents/[id]`, `/admin/fees`, `/admin/fees/structures`, structure form state | Terms and fee structures use active-school selectors; fee terms are filtered by session and amounts accept two decimal places. Most other directory/detail routes exist and use shared resource/detail components; school profile and settings are combined. |
| g1 user directory; g2 user edit; g3 role directory; g4 role permissions; g5 invite staff; g6 pending invitations; g7 parent setup/link child; g8 memberships/school switcher; g9 security/sessions; g10 insufficient permissions; g11 invitation state; g12 unverified/suspended state | `/admin/users`, `/admin/users/[id]`, `/admin/roles`, `/admin/roles/[id]`, `/admin/staff/invite`, `/admin/invitations`, `/parent/profile`, `/account/schools`, `/account/security`, shared access/invitation/account states | Staff invitation creation is now connected to the existing endpoint. Backend does not expose a pending-invitation list or role/user directory API; those and account security UI remain gaps. Parent profile/child pages exist but do not cover every setup state. |
| h1 administrator invoicing dashboard; h2 invoice directory/status; h3 single invoice; h4 bulk generation; h5 invoice details; h6 draft edit; h7 receipt; h8 parent linked children; h9 parent invoice/history; h10 accountant invoicing dashboard; h11 invoice states | `/admin/dashboard`, `/admin/invoices`, `/admin/invoices/new`, `/admin/invoices/bulk`, `/admin/invoices/[id]`, `/parent/dashboard`, `/parent/invoices`, `/parent/invoices/[id]`, `/accountant/dashboard`, shared loading/empty/error/success states | Core dashboards, invoice lists, creation, bulk, details and parent views exist; receipt/print and dedicated draft-edit flows need verification. |
| i1 wallet; i2 deposit; i3 transaction history; i4 wallet-funded invoice; i5 refunds/reversals; i6 school finance dashboard; i7 accountant transactions; i8 reconciliation; i9 ledger; i10 payment intents/webhooks; i11 reports/exports | `/parent/wallet`, `/parent/wallet/deposit`, `/parent/wallet/transactions`, `/parent/invoices/[id]`, `/admin/finance/refunds`, `/admin/finance`, `/accountant/finance/transactions`, `/admin/finance/reconciliation`, `/accountant/finance/ledger`, `/super-admin/finance/payment-events`, `/admin/finance/reports` | Wallet, deposit, transactions, finance dashboard, refunds, reconciliation and reports are present in current work. Dedicated ledger and super-admin payment-event screens are absent or need verification. |
| j1 collection dashboard; j2 policy directory; j3 policy form; j4 payment-plan selector; j5 parent consent; j6 plan dashboard; j7 instalment timeline; j8 monitoring; j9 failed-payment management; j10 accountant analytics; j11 collection reports; j12 parent notifications/states | `/admin/collections`, `/admin/collections/policies`, `/admin/collections/policies/new`, `/parent/payment-plans`, `/parent/payment-plans/[id]/authorize`, `/parent/payment-plans`, `/parent/payment-plans/[id]`, `/accountant/collections/monitoring`, `/accountant/collections/failed`, `/accountant/collections`, `/admin/collections/reports`, notification/state surfaces | Backend policy, plan, explicit authorization, withdrawal, attempt and dashboard APIs exist. Collection dashboards and parent plan surfaces exist; dedicated policy CRUD, plan detail/timeline, failed-attempt and notification screens need verification. |
| d1a payment gateways; d1b settlement batches; d1c compliance and KYC | `/super-admin/payment-gateways`, `/super-admin/settlement-batches`, `/super-admin/compliance` | Gateway configuration and sanitized webhook activity use a platform-superuser-only read API. Settlement batches and KYC display explicit backend-dependency/empty states; release, export, review, and approval operations are disabled until secure authoritative APIs exist. |
| Desktop and mobile application shell references | Shared responsive shell around authenticated route groups | Shared shell now uses the ScholVault brand lockup, a sticky navy desktop sidebar with workspace context and route icons, and the existing compact mobile menu. Search, notification and exact mobile bottom-navigation states remain outstanding. |

The additional **About Us** page requested in the brief has no separate Stitch screen. It should use the public-site design system and avoid unverified company/contact claims.

## Existing API integration map

The frontend centralizes credentialed, CSRF-protected requests and 401 refresh handling in `frontend/src/services/api.ts`. Existing typed clients include wallet, finance and collections services.

| Area | Existing API surface (prefix `/api/v1/`) | Frontend integration status |
| --- | --- | --- |
| Authentication/accounts | `auth/` login/logout/refresh, parent registration, email verification, password reset/change, current user, memberships, active-school switching, staff/parent invitations and status actions; `accounts/memberships/` | Staff invitation creation is wired to `POST /auth/invitations/staff/`; other missing admin/account routes are noted above. |
| School/academics | `schools/` profile/settings/dashboard and superuser-only `POST schools/onboard/`; `academics/` sessions, terms, classes and teacher assignments | Onboarding creates a tenant with default NGN/Africa-Lagos settings and an audit record. The existing `GET /schools/` endpoint powers the platform tenant overview; super-admins select a tenant before school-scoped administration. A school-admin invitation remains a separate step. |
| Student/parent | `students/`, `parents/` with relationship and link actions | Directory, form and detail pages are present in current work; route-level coverage is partial. |
| Fees/invoices | `fees/categories/`, `fees/structures/`; `invoices/` with detail, balance, payments, PDF, status views and bulk generation | Shared resource pages and invoice workflows exist; not every designed view is verified. |
| Wallet/payment | `wallets/`, `payments/initialize/`, payment status and webhook verification; `payments/platform-overview/`; refund APIs | Parent wallet and deposit client use existing endpoints; platform super-admin gateway screen reads real provider state, verified deposit aggregates, and sanitized webhook events. No provider credentials are exposed; settlement batches and compliance/KYC APIs are not implemented. Backend financial posting remains authoritative. |
| Finance | `finance/overview/`, reports/export and `finance/reconciliation/`; ledger reversal/adjustment APIs | Finance dashboard, reports and reconciliation clients exist. Export formats and ledger presentation need verification against actual responses. |
| Collections | `collections/`, `payment-plans/`, `payment-authorizations/`, `collection-attempts/` | Typed policy, plan, consent, withdrawal and attempt clients exist. UI must continue to require explicit parent consent and backend-confirmed posting. |
| Notifications/audit | `notifications/` currently has no URL patterns; `audit/` read-only endpoint | Notification UI cannot be fully connected until notification endpoints are exposed. |

## Reusable component inventory

- `PortalLayout` and per-role layouts: shared navigation frame (visual/mobile parity remains work).
- `BrandLogo` and `BrandIcon`: shared two-tone wordmark and split shield/open-book mark for public, auth and portal surfaces.
- `ProtectedPortal`, `AuthProvider`, and `PortalSessionControls`: session restore, route role gates, platform/school active-school selection and sign out.
- Authentication forms: login, registration, invitation acceptance, verification, forgot/reset password.
- `StaffInvitationForm`: typed, API-backed creation of staff invitations for the active school.
- `ResourcePage`, `RecordDetail`, `SchoolSettingsForm`: reusable API-backed management pages.
- `SchoolDashboard`, `ParentDashboard`, `FinanceDashboard`, `FinanceReportsIndex`, `FinanceReportPage`, `ReconciliationConsole`.
- `ParentWallet`, `ParentInvoiceDetail`, `SchoolCollectionDashboard`, `ParentPaymentDashboard`.
- `ApiStatus`, `PagePlaceholder`, and shared `apiRequest` error/CSRF handling.

## Missing backend functionality and dependencies

- Public contact form submission has no contact endpoint. Contact details and pricing are not approved/configured; do not fabricate them or show prices as final.
- Set `NEXT_PUBLIC_CONTACT_EMAIL` to a valid deployment-owned address to enable the Contact form's email-draft handoff; the user must send the draft. This is not a delivered enquiry API.
- No school-access request endpoint was found in the routed API.
- Notification URL patterns are empty, so notification preferences/delivery history cannot yet be wired end-to-end.
- No routed custom role/permission management API or dedicated list/detail UI was found. Existing backend role and invitation checks remain authoritative.
- The staff-invite design includes inviter-provided name and phone fields, but the existing create API accepts only email and role. Account names/phone are collected during invitation acceptance; expanding the creation payload needs a backend/API decision.
- Settlement batches have no payout integration, batch model, or platform API. The release/export controls remain disabled; do not infer settlements from ledger liabilities.
- Compliance/KYC has no filing model, review API, secure document workflow, or approved identity/bank verification integration. Do not collect or display BVN/NIN, CAC/TIN documents, or bank details until these dependencies and access controls are designed.
- No virtual-account integration was confirmed in the inspected provider code. Treat it as unavailable until provider support and eligibility are confirmed.
- Backend collection, refunds, reconciliation and export endpoints exist in the current worktree; verify migrations, permissions and tests before claiming production readiness.

## Implementation sequence

1. **Repository/API audit and 87-design inventory** — baseline mapping completed; a detailed visual-by-visual comparison of all Stitch screenshots remains outstanding. Preserve existing in-progress work.
2. **Design system and shared shells** — initial tokens, public layout, auth card and responsive portal navigation implemented; common operational controls and exact shell details remain.
3. **Public and authentication routes** — Home, Features, Pricing, About, Contact, How it works, Security and a branded 404 implemented. Auth card styling aligned; school request access, account activation and dedicated workspace selection remain.
4. **School management and access screens** — school configuration, academic and student/parent routes exist; staff invitation creation is now connected. Complete remaining invitation, user-directory and role/access flows only when the corresponding APIs exist.
5. **Financial interfaces** — verify existing wallet/deposit, invoice payment, refund, reconciliation, ledger and reports against posted API results.
6. **Automated collections** — finish policy, plan, consent/withdrawal, timeline, attempts and notification states without implying consent or successful posting.
7. **Quality assurance** — targeted Vitest/ESLint/TypeScript/build and relevant Django checks; test tenant boundaries, responsive layouts and critical financial flows.

## Verified implementation in this pass

- Implemented public routes: `/`, `/features`, `/how-it-works`, `/pricing`, `/about`, `/security`, `/contact`; added branded root 404 handling.
- Added shared public navigation/footer, page sections, FAQ accordions, responsive pricing cards and monthly/annual billing presentation.
- Contact form validates required information. With a configured `NEXT_PUBLIC_CONTACT_EMAIL`, it prepares an email draft for user submission; without a valid configured address it displays an explicit error. No server-side delivery is claimed.
- Updated the shared portal frame with the navy desktop sidebar, active route styling, pale workspace background and a compact mobile navigation menu; aligned the shared auth card with the Stitch palette.
- Added focused tests for the unconfigured contact delivery state and pricing-cycle interaction.
- Added `/admin/staff/invite`, a role/email invitation form wired to the existing tenant-authorized staff invitation API, plus success/error tests. Backend response IDs and expiry are used; no invitation token is exposed to the UI.
- Applied the supplied split navy/blue shield-and-book mark, two-tone ScholVault wordmark and surface-specific tagline across public/auth/portal branding; updated the favicon; and retained the responsive four-column footer with configured contact email only. Portal sidebar keeps the active-school context, route icons and sticky full-height layout.
- Added a persistent light/dark theme toggle to public, authentication and portal headers. Theme preference follows the device setting until selected, then persists in local storage and applies dark palette overrides across shared backgrounds, text, form controls, tables and status panels.
- Fixed platform super-admin academic-session creation by requiring an explicit active-school selection, listing available schools through the existing API, and returning a clear validation message when tenant context is missing.
- Added a platform-only super-admin dashboard as the post-login destination for global superusers. Its live tenant summary uses `GET /schools/`; a superuser-only switch control opens the school-admin dashboard, while school admins keep their existing route.
- Added the super-admin school-onboarding flow at `/super-admin/schools/new`, linked from the dashboard and sidebar. The form calls a platform-superuser-only API that validates and normalizes school codes, creates default NGN/Africa/Lagos settings, and records the operation in the audit log. Initial school-admin invitations remain a separate action.
- Added the super-admin Payment Gateways route backed by `GET /payments/platform-overview/`; it shows actual provider state, verified deposit/webhook aggregates, and sanitized searchable webhook events. It does not expose keys or claim live provider health, retries, or configuration writes.
- Added Stitch-referenced Settlement Batches and Compliance & KYC routes with explicit backend dependency notices and unavailable-record states. Batch release/export and KYC review/export controls are disabled; no sample financial or identity records are shown.
- Frontend verification: `npm run typecheck`, `npm run lint`, `npm run test` (6 files, 9 tests), and `npm run build` passed with the staff invitation route included. The route returned HTTP 200.
- Visual check confirmed the landing page stacks at a 390px mobile viewport and the pricing billing toggle and contact failure state are interactive. After aligning the local frontend URL, credentialed CORS preflight and the CSRF-cookie endpoint both returned HTTP 200 for `http://localhost:3001`.

## Technical risks

- The existing worktree is dirty with extensive unrelated-to-this-pass changes; changes must remain surgical and must not reset or discard that work.
- The screen inventory and route matrix cover all 87 supplied export folders, but only representative public, dashboard, mobile-shell and authentication screenshots were visually inspected in this pass. Do not treat this as completion of per-screen Stitch visual QA.
- Some existing routes use generic resource CRUD views. A route existing is not proof of Stitch fidelity or complete semantics.
- The local `.env` and `.env.example` allow both development origins on port 3001, and `FRONTEND_URL` now matches the recommended `http://localhost:3001` address for emailed links. The backend must be recreated to load the updated local value.
- Backend APIs and migrations are also in progress, so a UI must surface API errors and must not hide missing functionality behind fixture data.
- Contact/pricing details, virtual accounts and live payment processing require external approval/configuration. Paystack must remain sandbox-only.
- Financial state must only be rendered from backend-verified API responses; no frontend balance mutation or inferred successful deduction is acceptable.
