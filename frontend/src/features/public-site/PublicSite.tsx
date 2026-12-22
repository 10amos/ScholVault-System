import Link from "next/link";
import type { ReactNode } from "react";

import { BrandLogo } from "@/components/BrandLogo";
import { ThemeToggle } from "@/components/ThemeToggle";

const navigation = [
  { href: "/", label: "Home", id: "home" },
  { href: "/features", label: "Features", id: "features" },
  { href: "/how-it-works", label: "How it works", id: "how-it-works" },
  { href: "/pricing", label: "Pricing", id: "pricing" },
  { href: "/security", label: "Security", id: "security" },
  { href: "/contact", label: "Contact Us", id: "contact" },
];

function SiteNavigation({
  active,
  mobile = false,
}: {
  active: string;
  mobile?: boolean;
}) {
  return (
    <nav aria-label={mobile ? "Mobile navigation" : "Main navigation"}>
      <ul
        className={
          mobile ? "grid gap-1 py-2" : "hidden items-center gap-1 lg:flex"
        }
      >
        {navigation.map((item) => (
          <li key={item.id}>
            <Link
              aria-current={active === item.id ? "page" : undefined}
              className={`block rounded-full px-3 py-2 text-sm transition-colors ${
                active === item.id
                  ? "bg-indigo-100 text-sv-ink"
                  : "text-sv-muted hover:bg-sv-wash hover:text-sv-ink"
              }`}
              href={item.href}
            >
              {item.label}
            </Link>
          </li>
        ))}
        <li>
          <Link
            aria-current={active === "about" ? "page" : undefined}
            className={`block rounded-full px-3 py-2 text-sm transition-colors ${
              active === "about"
                ? "bg-indigo-100 text-sv-ink"
                : "text-sv-muted hover:bg-sv-wash hover:text-sv-ink"
            }`}
            href="/about"
          >
            About
          </Link>
        </li>
      </ul>
    </nav>
  );
}

export function PublicLayout({
  active,
  children,
}: {
  active: string;
  children: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-white text-sv-ink">
      <header className="relative z-10 border-b border-slate-100 bg-white">
        <div className="mx-auto flex min-h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
          <BrandLogo />
          <SiteNavigation active={active} />
          <div className="hidden items-center gap-2 sm:flex">
            <ThemeToggle />
            <Link
              className="rounded-lg bg-sv-wash px-4 py-2 text-sm font-medium text-sv-ink hover:bg-indigo-100"
              href="/login"
            >
              Sign In
            </Link>
            <Link
              className="rounded-lg bg-sv-navy px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
              href="/register"
            >
              Get Started
            </Link>
          </div>
          <ThemeToggle className="sm:hidden" />
          <details className="group relative sm:hidden">
            <summary className="list-none cursor-pointer rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue">
              <span className="sr-only">Open navigation menu</span>
              <svg
                aria-hidden="true"
                className="size-5"
                fill="none"
                viewBox="0 0 24 24"
              >
                <path
                  d="M4 6h16M4 12h16M4 18h16"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeWidth="1.8"
                />
              </svg>
            </summary>
            <div className="absolute right-0 top-12 w-64 rounded-xl border border-slate-200 bg-white p-3 shadow-lg">
              <SiteNavigation active={active} mobile />
              <div className="mt-2 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3">
                <Link
                  className="rounded-lg bg-sv-wash px-3 py-2 text-center text-sm font-medium"
                  href="/login"
                >
                  Sign In
                </Link>
                <Link
                  className="rounded-lg bg-sv-navy px-3 py-2 text-center text-sm font-medium text-white"
                  href="/register"
                >
                  Get Started
                </Link>
              </div>
            </div>
          </details>
        </div>
      </header>
      {children}
      <PublicFooter />
    </div>
  );
}

export function PublicFooter() {
  const contactEmail = process.env.NEXT_PUBLIC_CONTACT_EMAIL?.trim();

  return (
    <footer className="border-t border-slate-100 bg-white">
      <div className="mx-auto grid max-w-7xl gap-8 px-5 py-10 sm:grid-cols-2 sm:px-8 lg:grid-cols-4">
        <div>
          <BrandLogo />
          <p className="mt-3 max-w-xs text-sm leading-6 text-sv-muted">
            School-fee management and financial tools for schools and families.
          </p>
        </div>
        <div>
          <h2 className="text-sm font-semibold">Product</h2>
          <ul className="mt-3 space-y-2 text-sm text-sv-muted">
            <li>
              <Link className="hover:text-sv-blue" href="/features">
                Features
              </Link>
            </li>
            <li>
              <Link className="hover:text-sv-blue" href="/how-it-works">
                How it works
              </Link>
            </li>
            <li>
              <Link className="hover:text-sv-blue" href="/pricing">
                Pricing
              </Link>
            </li>
            <li>
              <Link className="hover:text-sv-blue" href="/about">
                About us
              </Link>
            </li>
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-semibold">Contact</h2>
          <ul className="mt-3 space-y-2 text-sm text-sv-muted">
            <li>
              <Link className="hover:text-sv-blue" href="/contact">
                Contact us
              </Link>
            </li>
            {contactEmail && (
              <li>
                <a
                  className="hover:text-sv-blue"
                  href={`mailto:${contactEmail}`}
                >
                  {contactEmail}
                </a>
              </li>
            )}
          </ul>
        </div>
        <div>
          <h2 className="text-sm font-semibold">Trust &amp; legal</h2>
          <ul className="mt-3 space-y-2 text-sm text-sv-muted">
            <li>
              <Link className="hover:text-sv-blue" href="/security">
                Security
              </Link>
            </li>
            <li>
              <Link className="hover:text-sv-blue" href="/about">
                About ScholVault
              </Link>
            </li>
            <li>
              <Link className="hover:text-sv-blue" href="/login">
                Sign in
              </Link>
            </li>
          </ul>
        </div>
      </div>
    </footer>
  );
}

export function PageIntro({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow: string;
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <div className="max-w-3xl">
      <p className="inline-flex rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold tracking-wide text-sv-ink">
        {eyebrow}
      </p>
      <h1 className="mt-5 text-4xl font-semibold leading-tight tracking-tight text-sv-ink sm:text-5xl">
        {title}
      </h1>
      <p className="mt-4 max-w-2xl text-base leading-7 text-sv-muted sm:text-lg">
        {description}
      </p>
      {actions && <div className="mt-6 flex flex-wrap gap-3">{actions}</div>}
    </div>
  );
}

export function PrimaryLink({
  children,
  href,
  secondary = false,
}: {
  children: ReactNode;
  href: string;
  secondary?: boolean;
}) {
  return (
    <Link
      className={`inline-flex min-h-11 items-center justify-center rounded-lg px-5 py-2.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue ${
        secondary
          ? "bg-sv-wash text-sv-ink hover:bg-indigo-100"
          : "bg-sv-navy text-white hover:bg-slate-800"
      }`}
      href={href}
    >
      {children}
    </Link>
  );
}

export function SectionHeading({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <div className="mb-7">
      <h2 className="text-2xl font-semibold tracking-tight text-sv-ink sm:text-3xl">
        {title}
      </h2>
      {description && (
        <p className="mt-2 max-w-3xl text-sm leading-6 text-sv-muted sm:text-base">
          {description}
        </p>
      )}
    </div>
  );
}

export function FeatureCard({
  title,
  description,
  index,
}: {
  title: string;
  description: string;
  index: number;
}) {
  return (
    <article className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm shadow-slate-900/[0.03]">
      <span
        aria-hidden="true"
        className="grid size-10 place-items-center rounded-xl bg-sv-wash text-sm font-semibold text-sv-blue"
      >
        {String(index).padStart(2, "0")}
      </span>
      <h3 className="mt-4 font-semibold text-sv-ink">{title}</h3>
      <p className="mt-2 text-sm leading-6 text-sv-muted">{description}</p>
    </article>
  );
}

export function CallToAction({
  title,
  description,
  primaryText = "Get Started",
  primaryHref = "/register",
  secondaryText = "Contact Us",
  secondaryHref = "/contact",
}: {
  title: string;
  description: string;
  primaryText?: string;
  primaryHref?: string;
  secondaryText?: string;
  secondaryHref?: string;
}) {
  return (
    <section className="mx-auto max-w-7xl px-5 py-10 sm:px-8 sm:py-14">
      <div className="flex flex-col gap-6 rounded-2xl bg-sv-navy p-7 text-white sm:flex-row sm:items-center sm:justify-between sm:p-9">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
          <p className="mt-2 text-sm leading-6 text-indigo-100">
            {description}
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-3">
          <PrimaryLink href={primaryHref}>{primaryText}</PrimaryLink>
          <Link
            className="inline-flex min-h-11 items-center justify-center rounded-lg px-4 text-sm font-medium text-white underline-offset-4 hover:underline"
            href={secondaryHref}
          >
            {secondaryText}
          </Link>
        </div>
      </div>
    </section>
  );
}

export function FaqList({
  items,
}: {
  items: Array<{ question: string; answer: string }>;
}) {
  return (
    <div className="space-y-2">
      {items.map((item, index) => (
        <details
          className="group rounded-xl border border-slate-100 bg-white p-4"
          key={item.question}
          open={index === 0}
        >
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium text-sv-ink marker:hidden focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue">
            {item.question}
            <span
              aria-hidden="true"
              className="text-sv-blue group-open:rotate-45"
            >
              +
            </span>
          </summary>
          <p className="mt-3 pr-7 text-sm leading-6 text-sv-muted">
            {item.answer}
          </p>
        </details>
      ))}
    </div>
  );
}
