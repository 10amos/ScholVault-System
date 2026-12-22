"use client";

import Link from "next/link";

const reports = [
  ["Daily transaction report", "daily"],
  ["Monthly financial report", "monthly"],
  ["Deposit report", "deposits"],
  ["Wallet liability report", "wallet-liabilities"],
  ["Invoice payment report", "invoice-payments"],
  ["Refund report", "refunds"],
  ["Outstanding invoice report", "outstanding-invoices"],
  ["Reconciliation report", "reconciliation"],
  ["Provider fee report", "provider-fees"],
  ["School settlement report", "school-settlement"],
] as const;

export function FinanceReportsIndex({
  portalBase = "/admin",
}: {
  portalBase?: string;
}) {
  return (
    <section className="space-y-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
          Financial reports
        </h1>
        <p className="mt-2 text-slate-600">
          Reports are scoped to your active school. CSV exports are recorded in
          the audit log.
        </p>
      </header>
      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {reports.map(([label, reportType]) => (
          <li key={reportType}>
            <Link
              className="block rounded-xl border border-slate-200 bg-white p-5 font-semibold text-blue-800 hover:border-blue-300 hover:bg-blue-50"
              href={`${portalBase}/finance/reports/view?type=${reportType}`}
            >
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
