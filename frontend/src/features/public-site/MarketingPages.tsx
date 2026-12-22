import Link from "next/link";

import { ContactInquiryForm } from "@/features/public-site/ContactInquiryForm";
import { PricingCycle } from "@/features/public-site/PricingCycle";
import {
  CallToAction,
  FeatureCard,
  FaqList,
  PageIntro,
  PrimaryLink,
  PublicLayout,
  SectionHeading,
} from "@/features/public-site/PublicSite";

const coreFeatures = [
  {
    title: "School and academic setup",
    description:
      "Manage school information, academic sessions, terms, classes and class arms in one workspace.",
  },
  {
    title: "Student and parent records",
    description:
      "Keep student records and parent-child relationships organised for school administration.",
  },
  {
    title: "Fee structures and invoicing",
    description:
      "Configure fee categories and structures, then prepare individual or bulk invoices.",
  },
  {
    title: "Parent wallets and payments",
    description:
      "Parents can fund a wallet through supported checkout and review posted transactions.",
  },
  {
    title: "Consent-based collection plans",
    description:
      "Scheduled collections require an explicit parent authorization and can be withdrawn.",
  },
  {
    title: "Financial reporting",
    description:
      "Review payment and invoice activity using backend-reported financial data.",
  },
];

const contactFaqs = [
  {
    question: "How can my school get started?",
    answer:
      "Send an enquiry to discuss onboarding. A school access request workflow is not yet available in the application.",
  },
  {
    question: "Can parents pay school fees online?",
    answer:
      "The platform includes wallet funding and payment integrations in sandbox mode. Payment status is confirmed by the backend.",
  },
  {
    question: "Does ScholVault support automated fee collection?",
    answer:
      "Collection plans require explicit parent authorization. A wallet account alone does not grant consent for scheduled deductions.",
  },
];

const pricingFaqs = [
  {
    question: "How much does ScholVault cost?",
    answer:
      "Subscription prices have not been approved. Contact the team for a quote; no sample amount shown here is a final price.",
  },
  {
    question: "Can I choose annual billing?",
    answer:
      "The billing presentation can be monthly or annual. Contract terms and final pricing will be confirmed during onboarding.",
  },
  {
    question: "Can I manage multiple schools?",
    answer:
      "The platform has school membership and tenant-scoped features. Confirm your deployment requirements with the team.",
  },
  {
    question: "Are gateway charges included?",
    answer:
      "Gateway fees depend on the payment provider and configuration and are not represented as included in a plan price.",
  },
];

const roleCards = [
  {
    title: "School administrators",
    description:
      "Configure the school, academic year and operational settings.",
  },
  {
    title: "Accountants",
    description:
      "Manage invoices, transactions and reconciliation workflows permitted by their role.",
  },
  {
    title: "Parents and guardians",
    description:
      "Review linked children, invoices, wallet activity and payment plan consent.",
  },
];

const securitySafeguards = [
  {
    title: "Tenant-aware school access",
    description:
      "School data access is scoped through backend tenant and membership permissions.",
  },
  {
    title: "Role-based authorization",
    description:
      "The backend remains authoritative for school administrator, accountant, teacher and parent access.",
  },
  {
    title: "Verified payment states",
    description:
      "The interface uses backend payment status; a browser redirect alone is not treated as payment confirmation.",
  },
  {
    title: "Ledger-based financial records",
    description:
      "Wallet balances and posted financial activity are derived from backend ledger services.",
  },
  {
    title: "Explicit collection consent",
    description:
      "A parent must authorize a scheduled payment plan separately; authorization can be withdrawn.",
  },
  {
    title: "Account and session controls",
    description:
      "Authentication, verification and role checks are handled through the existing account services.",
  },
];

export function HomePage() {
  return (
    <PublicLayout active="home">
      <main>
        <section className="mx-auto grid max-w-7xl items-center gap-10 px-5 py-14 sm:px-8 sm:py-20 lg:grid-cols-[1.15fr_0.85fr]">
          <div>
            <PageIntro
              actions={
                <>
                  <PrimaryLink href="/register">Get Started</PrimaryLink>
                  <PrimaryLink href="/login" secondary>
                    Sign In
                  </PrimaryLink>
                </>
              }
              description="Bring school setup, fee structures, digital invoices, parent payments and financial reporting into one tenant-aware platform."
              eyebrow="Built for Nigerian schools and families"
              title="Simplify school fee management. Empower every parent."
            />
            <ul className="mt-7 flex flex-wrap gap-x-6 gap-y-3 text-xs font-medium text-sv-muted sm:text-sm">
              <li>
                <span className="mr-2 text-sv-teal">✓</span>Clear fee records
              </li>
              <li>
                <span className="mr-2 text-sv-teal">✓</span>Verified payment
                status
              </li>
              <li>
                <span className="mr-2 text-sv-teal">✓</span>Explicit collection
                consent
              </li>
            </ul>
          </div>
          <div className="rounded-3xl bg-sv-canvas p-5 sm:p-7">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-xs text-sv-muted">Illustrative interface</p>
                <h2 className="mt-1 font-semibold">School finance overview</h2>
              </div>
              <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-medium text-emerald-900">
                Backend verified
              </span>
            </div>
            <div className="mt-5 grid grid-cols-2 gap-3">
              {[
                "Fees collected",
                "Outstanding balance",
                "Collection status",
                "Enrolled students",
              ].map((item) => (
                <div className="rounded-xl bg-white p-4" key={item}>
                  <p className="text-xs text-sv-muted">{item}</p>
                  <p className="mt-3 h-3 w-24 rounded bg-sv-wash" />
                </div>
              ))}
            </div>
            <div className="mt-3 rounded-xl bg-white p-4">
              <div className="flex items-center justify-between gap-3 text-sm font-medium">
                <span>Collection progress</span>
                <span className="text-xs text-sv-muted">Term overview</span>
              </div>
              <div className="mt-4 space-y-3">
                <div className="h-2 rounded-full bg-sv-wash">
                  <div className="h-2 w-3/4 rounded-full bg-sv-blue" />
                </div>
                <div className="h-2 rounded-full bg-sv-wash">
                  <div className="h-2 w-1/2 rounded-full bg-sv-teal" />
                </div>
              </div>
              <p className="mt-3 text-xs text-sv-muted">
                Illustrative preview; live school data appears only in an
                authorized workspace.
              </p>
            </div>
          </div>
        </section>

        <section className="bg-sv-canvas px-5 py-14 sm:px-8 sm:py-16">
          <div className="mx-auto max-w-7xl">
            <SectionHeading
              description="Tools for school administrators, bursars, accountants and parents, connected across the fee lifecycle."
              title="Built for bursars, administrators and parents"
            />
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {coreFeatures.map((feature, index) => (
                <FeatureCard
                  {...feature}
                  index={index + 1}
                  key={feature.title}
                />
              ))}
            </div>
            <div className="mt-7">
              <PrimaryLink href="/features" secondary>
                Explore all features
              </PrimaryLink>
            </div>
          </div>
        </section>

        <section className="bg-sv-wash px-5 py-14 sm:px-8 sm:py-16">
          <div className="mx-auto max-w-7xl">
            <SectionHeading title="How ScholVault works" />
            <div className="grid gap-4 md:grid-cols-3">
              {[
                [
                  "Step 1",
                  "Configure sessions and fees",
                  "Set academic terms, classes and fee structures for your school.",
                ],
                [
                  "Step 2",
                  "Issue invoices and receive payments",
                  "Families view invoices and use the payment methods available to their school.",
                ],
                [
                  "Step 3",
                  "Verify and review",
                  "Backend-confirmed payments feed into transaction records and financial reports.",
                ],
              ].map(([step, title, description]) => (
                <article className="rounded-2xl bg-white p-6" key={step}>
                  <p className="text-sm font-semibold text-sv-blue">{step}</p>
                  <h3 className="mt-3 font-semibold">{title}</h3>
                  <p className="mt-2 text-sm leading-6 text-sv-muted">
                    {description}
                  </p>
                </article>
              ))}
            </div>
            <div className="mt-7">
              <PrimaryLink href="/how-it-works" secondary>
                See the full process
              </PrimaryLink>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-5 py-10 sm:px-8 sm:py-14">
          <div className="flex flex-col gap-5 rounded-2xl bg-sv-navy p-7 text-white sm:flex-row sm:items-center sm:justify-between sm:p-9">
            <div>
              <h2 className="text-2xl font-semibold">
                Financial workflows with clear safeguards
              </h2>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-indigo-100">
                School data is tenant-scoped. Payment status comes from backend
                verification, and scheduled wallet deductions require a separate
                parent authorization.
              </p>
            </div>
            <PrimaryLink href="/security" secondary>
              Security overview
            </PrimaryLink>
          </div>
        </section>
      </main>
    </PublicLayout>
  );
}

export function FeaturesPage() {
  return (
    <PublicLayout active="features">
      <main>
        <section className="mx-auto max-w-7xl px-5 py-14 sm:px-8 sm:py-20">
          <PageIntro
            actions={
              <>
                <PrimaryLink href="/register">Get Started</PrimaryLink>
                <PrimaryLink href="/pricing" secondary>
                  View Pricing
                </PrimaryLink>
              </>
            }
            description="Connect academic administration, fee structures, digital invoicing, parent payments, collections and financial reporting in one school workspace."
            eyebrow="Platform capabilities"
            title="The tools schools need to manage fees and collections"
          />
        </section>
        <section className="bg-sv-canvas px-5 py-14 sm:px-8">
          <div className="mx-auto max-w-7xl">
            <SectionHeading
              title="A connected module suite"
              description="Manage the work across school administrators, accountants and parents."
            />
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {coreFeatures.map((feature, index) => (
                <FeatureCard
                  {...feature}
                  index={index + 1}
                  key={feature.title}
                />
              ))}
            </div>
          </div>
        </section>
        <CallToAction
          description="See how the workflows fit your school's term calendar and collection process."
          secondaryText="Request a demo"
          title="Ready to bring clarity to school finances?"
        />
      </main>
    </PublicLayout>
  );
}

export function HowItWorksPage() {
  const steps = [
    [
      "01 · School configuration",
      "Set sessions, terms, classes and fee structures",
      "Administrators prepare the academic setup and school fee categories before invoice generation.",
    ],
    [
      "02 · Enrolment and invoicing",
      "Link students, parents and invoices",
      "School staff manage student records, connect parent accounts and create individual or bulk invoices.",
    ],
    [
      "03 · Parent payments and plans",
      "Pay through available methods or opt in to a plan",
      "Parents can fund an available wallet and review payment plans. Scheduled deductions require an explicit, separate authorization.",
    ],
    [
      "04 · Verification and reporting",
      "Review confirmed transactions",
      "Payment verification and financial posting happen on the backend before a transaction is shown as successful.",
    ],
  ];

  return (
    <PublicLayout active="how-it-works">
      <main>
        <section className="mx-auto max-w-7xl px-5 py-14 sm:px-8 sm:py-20">
          <PageIntro
            actions={
              <>
                <PrimaryLink href="/register">Get Started</PrimaryLink>
                <PrimaryLink href="/contact" secondary>
                  Request a demo
                </PrimaryLink>
              </>
            }
            description="Follow a clear path from school setup to invoicing, parent payments and verified financial reporting."
            eyebrow="End-to-end fee lifecycle"
            title="From school setup to verified reconciliation"
          />
        </section>
        <section className="bg-sv-canvas px-5 py-14 sm:px-8">
          <div className="mx-auto max-w-7xl">
            <SectionHeading title="Four connected steps" />
            <div className="grid gap-4 md:grid-cols-2">
              {steps.map(([step, title, description]) => (
                <article className="rounded-2xl bg-white p-6 sm:p-8" key={step}>
                  <p className="text-sm font-medium text-sv-blue">{step}</p>
                  <h2 className="mt-3 text-lg font-semibold">{title}</h2>
                  <p className="mt-2 text-sm leading-6 text-sv-muted">
                    {description}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </section>
        <section className="mx-auto max-w-7xl px-5 py-14 sm:px-8">
          <SectionHeading title="A focused workspace for every role" />
          <div className="grid gap-4 md:grid-cols-3">
            {roleCards.map(({ title, description }, index) => (
              <FeatureCard
                description={description}
                index={index + 1}
                key={title}
                title={title}
              />
            ))}
          </div>
        </section>
        <CallToAction
          description="Talk with the team about your school setup and workflows."
          title="See how ScholVault fits your school"
        />
      </main>
    </PublicLayout>
  );
}

export function PricingPage() {
  return (
    <PublicLayout active="pricing">
      <main>
        <section className="mx-auto max-w-7xl px-5 py-14 text-center sm:px-8 sm:py-20">
          <p className="inline-flex rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-sv-ink">
            Nigerian Naira subscription plans
          </p>
          <h1 className="mx-auto mt-5 max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-5xl">
            Plans shaped around your school&apos;s needs
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-base leading-7 text-sv-muted">
            Compare capabilities and choose a billing presentation. Final
            subscription prices are not yet approved.
          </p>
          <PricingCycle />
        </section>
        <section className="bg-sv-canvas px-5 py-12 sm:px-8">
          <div className="mx-auto max-w-7xl">
            <SectionHeading
              title="Compare plan capabilities"
              description="Plan names and capabilities are indicative until commercial terms are approved."
            />
            <div className="overflow-x-auto rounded-2xl border border-slate-100 bg-white">
              <table className="w-full min-w-[640px] border-collapse text-left text-sm">
                <thead className="bg-sv-wash">
                  <tr>
                    {[
                      "Capability",
                      "Starter",
                      "Professional",
                      "Enterprise",
                    ].map((cell) => (
                      <th className="px-4 py-3 font-semibold" key={cell}>
                        {cell}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {[
                    [
                      "Student and parent records",
                      "Included",
                      "Included",
                      "Included",
                    ],
                    [
                      "Academic and fee setup",
                      "Included",
                      "Included",
                      "Included",
                    ],
                    [
                      "Digital invoicing",
                      "Core workflows",
                      "Advanced workflows",
                      "Custom workflows",
                    ],
                    [
                      "Parent wallet and payments",
                      "—",
                      "Available modules",
                      "Available modules",
                    ],
                    [
                      "Consent-based collections",
                      "—",
                      "Available modules",
                      "Available modules",
                    ],
                    [
                      "Multi-school administration",
                      "—",
                      "—",
                      "Discuss requirements",
                    ],
                  ].map((row) => (
                    <tr key={row[0]}>
                      {row.map((cell, index) => (
                        <td
                          className={`px-4 py-4 ${index === 0 ? "font-medium" : "text-sv-muted"}`}
                          key={`${row[0]}-${index}`}
                        >
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>
        <section className="mx-auto grid max-w-7xl gap-6 px-5 py-14 sm:px-8 lg:grid-cols-[0.7fr_1.3fr]">
          <SectionHeading
            title="Pricing questions"
            description="We will confirm subscription and onboarding details during an enquiry."
          />
          <FaqList items={pricingFaqs} />
        </section>
        <CallToAction
          description="Discuss plans, onboarding and requirements with the ScholVault team."
          primaryText="Contact Sales"
          primaryHref="/contact"
          secondaryText="Get Started"
          secondaryHref="/register"
          title="Need a custom solution?"
        />
      </main>
    </PublicLayout>
  );
}

export function AboutPage() {
  return (
    <PublicLayout active="about">
      <main>
        <section className="mx-auto max-w-7xl px-5 py-16 sm:px-8 sm:py-24">
          <PageIntro
            actions={
              <>
                <PrimaryLink href="/features">Explore the platform</PrimaryLink>
                <PrimaryLink href="/contact" secondary>
                  Contact us
                </PrimaryLink>
              </>
            }
            description="ScholVault brings school fee administration and family payment workflows into a shared, transparent digital experience."
            eyebrow="About ScholVault"
            title="A clearer way to manage school-fee operations"
          />
        </section>
        <section className="bg-sv-canvas px-5 py-14 sm:px-8">
          <div className="mx-auto grid max-w-7xl gap-5 md:grid-cols-2">
            <article className="rounded-2xl bg-white p-7">
              <h2 className="text-xl font-semibold">Our mission</h2>
              <p className="mt-3 text-sm leading-6 text-sv-muted">
                Make school fee administration easier to understand by
                connecting academic setup, invoicing, parent payments and
                financial records.
              </p>
            </article>
            <article className="rounded-2xl bg-white p-7">
              <h2 className="text-xl font-semibold">Our vision</h2>
              <p className="mt-3 text-sm leading-6 text-sv-muted">
                Help schools and families work from accurate, timely information
                throughout the school-fee lifecycle.
              </p>
            </article>
          </div>
        </section>
        <CallToAction
          description="Learn more about the product and its supported workflows."
          title="Discover the ScholVault platform"
        />
      </main>
    </PublicLayout>
  );
}

export function SecurityPage() {
  return (
    <PublicLayout active="security">
      <main>
        <section className="mx-auto max-w-7xl px-5 py-14 sm:px-8 sm:py-20">
          <PageIntro
            actions={
              <>
                <PrimaryLink href="/contact">Contact us</PrimaryLink>
                <PrimaryLink href="/register" secondary>
                  Get Started
                </PrimaryLink>
              </>
            }
            description="ScholVault's financial workflows are built around tenant-scoped access, backend verification and explicit authorization for scheduled wallet deductions."
            eyebrow="Security and financial controls"
            title="Designed for financial integrity and clear consent"
          />
        </section>
        <section className="bg-sv-canvas px-5 py-14 sm:px-8">
          <div className="mx-auto max-w-7xl">
            <SectionHeading
              title="Core safeguards"
              description="Security controls are enforced by the application and backend; hiding a control in the interface is not an authorization boundary."
            />
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {securitySafeguards.map(({ title, description }, index) => (
                <FeatureCard
                  description={description}
                  index={index + 1}
                  key={title}
                  title={title}
                />
              ))}
            </div>
          </div>
        </section>
        <section className="mx-auto max-w-7xl px-5 py-14 sm:px-8">
          <SectionHeading title="Separation of responsibilities" />
          <div className="overflow-x-auto rounded-2xl border border-slate-100">
            <table className="w-full min-w-[620px] border-collapse text-left text-sm">
              <thead className="bg-sv-wash">
                <tr>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Typical workspace</th>
                  <th className="px-4 py-3">Financial access</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                <tr>
                  <td className="px-4 py-4 font-medium">
                    School administrator
                  </td>
                  <td className="px-4 py-4">
                    School setup, students, staff and fees
                  </td>
                  <td className="px-4 py-4">
                    Access controlled by backend permissions
                  </td>
                </tr>
                <tr>
                  <td className="px-4 py-4 font-medium">School accountant</td>
                  <td className="px-4 py-4">
                    Invoices, transactions and reconciliation
                  </td>
                  <td className="px-4 py-4">
                    Financial actions controlled by backend permissions
                  </td>
                </tr>
                <tr>
                  <td className="px-4 py-4 font-medium">Parent or guardian</td>
                  <td className="px-4 py-4">
                    Linked children, invoices and wallet
                  </td>
                  <td className="px-4 py-4">
                    Own permitted records and explicit deduction consent
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <CallToAction
          description="Ask about tenant isolation, payment verification and available controls."
          title="Questions about security or data handling?"
        />
      </main>
    </PublicLayout>
  );
}

export function ContactPage() {
  const contactEmail = process.env.NEXT_PUBLIC_CONTACT_EMAIL?.trim();
  return (
    <PublicLayout active="contact">
      <main>
        <section className="mx-auto max-w-7xl px-5 py-14 sm:px-8 sm:py-16">
          <PageIntro
            description="Choose the enquiry type that best matches what you need. We do not publish unverified phone numbers or office addresses."
            eyebrow="Contact ScholVault"
            title="Let's make school-fee management simpler"
          />
        </section>
        <section className="bg-sv-canvas px-5 py-12 sm:px-8 sm:py-14">
          <div className="mx-auto grid max-w-7xl gap-6 lg:grid-cols-[0.8fr_1.2fr]">
            <div className="space-y-4">
              <SectionHeading
                title="Reach the right team"
                description="Contact details can be configured for your deployment."
              />
              {[
                ["Sales enquiries", "Pricing, onboarding and school plans"],
                ["Product support", "Technical assistance and account help"],
                ["Partnerships", "School, payment and integration enquiries"],
                ["Demonstrations", "Arrange a product walkthrough"],
              ].map(([title, description]) => (
                <article className="rounded-2xl bg-white p-5" key={title}>
                  <h3 className="font-semibold">{title}</h3>
                  <p className="mt-1 text-sm text-sv-muted">{description}</p>
                  {contactEmail ? (
                    <a
                      className="mt-3 inline-block text-sm text-sv-blue underline underline-offset-2"
                      href={`mailto:${contactEmail}`}
                    >
                      {contactEmail}
                    </a>
                  ) : (
                    <p className="mt-3 text-xs text-sv-muted">
                      Contact email is not configured.
                    </p>
                  )}
                </article>
              ))}
            </div>
            <ContactInquiryForm />
          </div>
        </section>
        <section className="mx-auto grid max-w-7xl gap-6 px-5 py-14 sm:px-8 lg:grid-cols-[0.7fr_1.3fr]">
          <SectionHeading
            title="Frequently asked questions"
            description="Quick answers about onboarding, payments and support."
          />
          <FaqList items={contactFaqs} />
        </section>
        <section className="mx-auto max-w-7xl px-5 pb-12 sm:px-8">
          <div className="flex flex-col items-start justify-between gap-4 rounded-2xl bg-white p-6 sm:flex-row sm:items-center">
            <div>
              <h2 className="font-semibold">Existing ScholVault user?</h2>
              <p className="mt-1 text-sm text-sv-muted">
                Sign in to your workspace for account-specific support.
              </p>
            </div>
            <Link
              className="rounded-lg bg-sv-wash px-4 py-2.5 text-sm font-medium hover:bg-indigo-100"
              href="/login"
            >
              Sign in
            </Link>
          </div>
        </section>
      </main>
    </PublicLayout>
  );
}
