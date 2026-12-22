"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getFinanceOverview,
  getFinanceReport,
  type FinanceReport,
  type FinanceSummary,
} from "@/services/finance";

const cards: { key: keyof FinanceSummary; label: string; money?: boolean }[] = [
  { key: "total_wallet_deposits", label: "Wallet deposits", money: true },
  {
    key: "parent_wallet_liabilities",
    label: "Parent wallet liabilities",
    money: true,
  },
  { key: "total_invoice_payments", label: "Invoice payments", money: true },
  {
    key: "total_outstanding_invoices",
    label: "Outstanding invoices",
    money: true,
  },
  { key: "total_refunds", label: "Successful refunds", money: true },
  { key: "pending_payments", label: "Pending payments" },
  { key: "failed_payments", label: "Failed payments" },
  { key: "unreconciled_transactions", label: "Open reconciliation items" },
  {
    key: "payment_processing_charges",
    label: "Processing charges",
    money: true,
  },
  {
    key: "school_settlement_liabilities",
    label: "Settlement liabilities",
    money: true,
  },
  {
    key: "net_collection_activity",
    label: "Net collection activity",
    money: true,
  },
];

function amount(value: string | number, currency = "NGN") {
  return `${currency} ${Number(value).toLocaleString("en-NG", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function FinanceDashboard({
  portalBase = "/admin",
}: {
  portalBase?: string;
}) {
  const [summary, setSummary] = useState<FinanceSummary | null>(null);
  const [daily, setDaily] = useState<FinanceReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [overview, report] = await Promise.all([
          getFinanceOverview(),
          getFinanceReport("daily"),
        ]);
        if (active) {
          setSummary(overview);
          setDaily(report);
          setError(null);
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load financial activity.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <p role="status">Loading finance overview…</p>;

  const chartRows = (daily?.results ?? []).slice(-14);
  const maxAmount = Math.max(
    1,
    ...chartRows.map((row) => Number(row.amount ?? 0)),
  );
  const navigationLinks: { label: string; href: string }[] =
    portalBase === "/admin"
      ? [
          { label: "Transactions", href: `${portalBase}/finance/transactions` },
          { label: "Deposits", href: `${portalBase}/finance/deposits` },
          { label: "Refunds", href: `${portalBase}/finance/refunds` },
          {
            label: "Reconciliation",
            href: `${portalBase}/finance/reconciliation`,
          },
          { label: "Settlements", href: `${portalBase}/finance/settlements` },
          { label: "Reports", href: `${portalBase}/finance/reports` },
        ]
      : [
          { label: "Transactions", href: `${portalBase}/finance/transactions` },
          { label: "Reports", href: `${portalBase}/finance/reports` },
        ];

  return (
    <section className="space-y-7">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          ScholVault finance
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          Finance overview
        </h1>
        <p className="mt-2 text-slate-600">
          Figures are derived from posted ledger entries, invoice allocations,
          refunds, and payment intents for the active school.
        </p>
      </header>

      {error && (
        <p className="rounded-md bg-red-50 p-4 text-red-800" role="alert">
          {error}
        </p>
      )}
      {!summary ? (
        <p className="rounded-xl border border-slate-200 bg-white p-5 text-slate-700">
          Financial summary is unavailable.
        </p>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {cards.map(({ key, label, money }) => (
              <article
                className="rounded-xl border border-slate-200 bg-white p-5"
                key={key}
              >
                <h2 className="text-sm font-medium text-slate-600">{label}</h2>
                <p className="mt-2 text-2xl font-semibold text-slate-950">
                  {money
                    ? amount(String(summary[key]), summary.currency)
                    : summary[key]}
                </p>
              </article>
            ))}
          </div>

          <section
            aria-label="Recent posted transaction activity"
            className="rounded-xl border border-slate-200 bg-white p-5"
            role="img"
          >
            <h2 className="font-semibold text-slate-900">
              Daily posted activity
            </h2>
            {chartRows.length === 0 ? (
              <p className="mt-4 text-sm text-slate-600">
                Posted ledger activity will appear here.
              </p>
            ) : (
              <div className="mt-5 flex h-48 items-end gap-2 overflow-x-auto border-b border-slate-200 pb-2">
                {chartRows.map((row, index) => {
                  const height = Math.max(
                    4,
                    (Number(row.amount ?? 0) / maxAmount) * 100,
                  );
                  return (
                    <div
                      aria-label={`${String(row.day)} ${String(row.transaction_type)} ${amount(String(row.amount ?? "0"))}`}
                      className="flex h-full min-w-8 flex-col justify-end"
                      key={`${String(row.day)}-${String(row.transaction_type)}-${index}`}
                      title={`${String(row.day)} · ${String(row.transaction_type)} · ${amount(String(row.amount ?? "0"))}`}
                    >
                      <div
                        className="w-full rounded-t bg-blue-700"
                        style={{ height: `${height}%` }}
                      />
                      <span className="sr-only">
                        {row.day} {row.transaction_type} {row.amount}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </section>
          <nav aria-label="Finance reports" className="flex flex-wrap gap-3">
            {navigationLinks.map(({ label, href }) => (
              <Link
                className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-50"
                href={href}
                key={href}
              >
                {label}
              </Link>
            ))}
          </nav>
        </>
      )}
    </section>
  );
}
