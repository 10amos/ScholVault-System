"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { BrandLogo } from "@/components/BrandLogo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { PortalSessionControls } from "@/features/authentication/components/PortalSessionControls";
import { useAuth } from "@/features/authentication/hooks/useAuth";

type PortalLink = {
  href: string;
  label: string;
};

type PortalLayoutProps = {
  children: ReactNode;
  links: PortalLink[];
  portalName: string;
};

function getNavigationIcon(label: string) {
  const value = label.toLowerCase();
  if (value.includes("dashboard")) {
    return "M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z";
  }
  if (
    value.includes("student") ||
    value.includes("parent") ||
    value.includes("child")
  ) {
    return "M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m6-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm7-3h4m-2-2v4";
  }
  if (
    value.includes("academic") ||
    value.includes("term") ||
    value.includes("class")
  ) {
    return "M4 5h16v16H4zM8 3v4m8-4v4M4 10h16";
  }
  if (value.includes("fee") || value.includes("invoice")) {
    return "M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h7";
  }
  if (
    value.includes("collection") ||
    value.includes("payment") ||
    value.includes("wallet")
  ) {
    return "M3 6h18v14H3zM3 9h18M7 15h4";
  }
  if (value.includes("setting")) {
    return "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zm0-5v2m0 14v2m9-9h-2M5 12H3m15.36-6.36-1.42 1.42M7.06 16.94l-1.42 1.42m12.72 0-1.42-1.42M7.06 7.06 5.64 5.64";
  }
  if (
    value.includes("finance") ||
    value.includes("transaction") ||
    value.includes("report")
  ) {
    return "M4 20V10m5 10V4m5 16v-7m5 7V7";
  }
  if (value.includes("staff") || value.includes("invite")) {
    return "M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m6-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm9-3v6m-3-3h6";
  }
  return "M4 5h16v14H4zM8 9h8m-8 4h8";
}

function NavigationIcon({ label }: { label: string }) {
  return (
    <svg
      aria-hidden="true"
      className="size-5 shrink-0"
      fill="none"
      viewBox="0 0 24 24"
    >
      <path
        d={getNavigationIcon(label)}
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.7"
      />
    </svg>
  );
}

export function PortalLayout({
  children,
  links,
  portalName,
}: PortalLayoutProps) {
  const pathname = usePathname();
  const { user } = useAuth();
  const activeSchoolName = user?.active_school?.name;
  const isPlatformAdmin = pathname.startsWith("/super-admin");
  const activeHref = [...links]
    .sort((left, right) => right.href.length - left.href.length)
    .find(
      (link) => pathname === link.href || pathname.startsWith(`${link.href}/`),
    )?.href;

  return (
    <div className="min-h-screen bg-sv-canvas md:grid md:grid-cols-[16rem_minmax(0,1fr)]">
      <aside className="sticky top-0 hidden h-screen flex-col bg-sv-navy p-4 text-white md:flex">
        <BrandLogo
          className="px-2 py-3"
          size="medium"
          tagline="Trusted institutional ledger"
          tone="light"
        />
        <div className="mx-2 mt-4 rounded-lg bg-white/10 px-3 py-2">
          <p className="text-xs font-medium text-indigo-100">
            {activeSchoolName ? "School tenant" : "Workspace"}
          </p>
          <p className="mt-1 truncate text-sm font-semibold">
            {activeSchoolName ?? portalName}
          </p>
        </div>
        <nav
          aria-label={`${portalName} navigation`}
          className="mt-6 min-h-0 flex-1 overflow-y-auto"
        >
          <ul className="space-y-1">
            {links.map((link) => {
              const active = link.href === activeHref;
              return (
                <li key={link.href}>
                  <Link
                    aria-current={active ? "page" : undefined}
                    className={`flex min-h-10 items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${
                      active
                        ? "bg-blue-700 font-medium text-white"
                        : "text-indigo-100 hover:bg-white/10 hover:text-white"
                    }`}
                    href={link.href}
                  >
                    <NavigationIcon label={link.label} />
                    {link.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className="mt-6 flex items-center gap-2 border-t border-white/10 px-2 pt-4 text-xs text-indigo-100">
          <svg
            aria-hidden="true"
            className="size-4 shrink-0"
            fill="none"
            viewBox="0 0 24 24"
          >
            <path
              d="M12 3 5 6v5c0 4.5 2.9 8.3 7 10 4.1-1.7 7-5.5 7-10V6l-7-3zm-3 9 2 2 4-4"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.7"
            />
          </svg>
          <span>Tenant-scoped workspace</span>
        </div>
      </aside>
      <div className="flex min-h-screen min-w-0 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 bg-white px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <BrandLogo
              className="md:hidden"
              size="small"
              tagline=""
              tone="dark"
            />
            {activeSchoolName && (
              <span className="hidden max-w-40 truncate text-xs text-sv-muted sm:inline md:hidden">
                {activeSchoolName}
              </span>
            )}
            <span className="hidden text-sm text-sv-muted md:inline">
              {portalName}
            </span>
            <details className="relative md:hidden">
              <summary className="cursor-pointer rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium">
                Menu
              </summary>
              <nav
                aria-label={`${portalName} navigation`}
                className="absolute left-0 top-11 z-20 w-64 rounded-xl border border-slate-200 bg-white p-2 shadow-lg"
              >
                <ul className="space-y-1">
                  {links.map((link) => {
                    const active = link.href === activeHref;
                    return (
                      <li key={link.href}>
                        <Link
                          aria-current={active ? "page" : undefined}
                          className={`block rounded-lg px-3 py-2 text-sm ${
                            active
                              ? "bg-indigo-100 font-medium text-sv-ink"
                              : "text-slate-700 hover:bg-sv-canvas"
                          }`}
                          href={link.href}
                        >
                          <span className="flex items-center gap-3">
                            <NavigationIcon label={link.label} />
                            {link.label}
                          </span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </nav>
            </details>
          </div>
          <div className="flex items-center gap-3">
            {user?.is_superuser && (
              <Link
                className="inline-flex min-h-9 items-center rounded-lg bg-sv-navy px-3 py-2 text-sm font-medium text-white hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue"
                href={
                  isPlatformAdmin
                    ? "/admin/dashboard"
                    : "/super-admin/dashboard"
                }
              >
                {isPlatformAdmin
                  ? "Switch to School Admin Dashboard"
                  : "Switch to Super Admin Dashboard"}
              </Link>
            )}
            <ThemeToggle />
            <PortalSessionControls />
          </div>
        </header>
        <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
