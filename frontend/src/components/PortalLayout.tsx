import Link from "next/link";
import type { ReactNode } from "react";

import { PortalSessionControls } from "@/features/authentication/components/PortalSessionControls";

type PortalLink = {
  href: string;
  label: string;
};

type PortalLayoutProps = {
  children: ReactNode;
  links: PortalLink[];
  portalName: string;
};

export function PortalLayout({
  children,
  links,
  portalName,
}: PortalLayoutProps) {
  return (
    <div className="min-h-screen bg-slate-50 md:grid md:grid-cols-[15rem_1fr]">
      <aside className="border-b border-slate-200 bg-white p-5 md:min-h-screen md:border-b-0 md:border-r">
        <Link
          className="text-lg font-semibold tracking-tight text-slate-950"
          href="/"
        >
          ScholVault
        </Link>
        <p className="mt-1 text-sm text-slate-500">{portalName}</p>
        <nav aria-label={`${portalName} navigation`} className="mt-6">
          <ul className="flex flex-wrap gap-2 md:flex-col">
            {links.map((link) => (
              <li key={link.href}>
                <Link
                  className="block rounded-md px-3 py-2 text-sm text-slate-700 hover:bg-slate-100 hover:text-slate-950"
                  href={link.href}
                >
                  {link.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </aside>
      <main className="min-w-0 p-6 md:p-10">
        <header className="mb-8 flex justify-end">
          <PortalSessionControls />
        </header>
        {children}
      </main>
    </div>
  );
}
