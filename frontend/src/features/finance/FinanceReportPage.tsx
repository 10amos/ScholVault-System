"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError, apiUrl } from "@/services/api";
import {
  getFinanceExportUrl,
  getFinanceReport,
  type FinanceFilters,
  type FinanceReport,
} from "@/services/finance";

type Props = {
  title: string;
  reportType: string;
  portalBase?: string;
};

const filterFields: { key: keyof FinanceFilters; label: string }[] = [
  { key: "date_from", label: "From date" },
  { key: "date_to", label: "To date" },
  { key: "academic_session", label: "Academic session ID" },
  { key: "term", label: "Term ID" },
  { key: "parent", label: "Parent ID" },
  { key: "student", label: "Student ID" },
  { key: "fee_category", label: "Fee category ID" },
  { key: "transaction_type", label: "Transaction type" },
  { key: "status", label: "Status" },
  { key: "provider", label: "Provider" },
];

export function FinanceReportPage({
  title,
  reportType,
  portalBase = "/admin",
}: Props) {
  const [filters, setFilters] = useState<FinanceFilters>({});
  const [report, setReport] = useState<FinanceReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setReport(await getFinanceReport(reportType, filters));
      setError(null);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to load this financial report.",
      );
    } finally {
      setLoading(false);
    }
  }, [filters, reportType]);

  useEffect(() => {
    async function fetchReport() {
      await load();
    }
    void fetchReport();
  }, [load]);

  const exportUrl = apiUrl(getFinanceExportUrl(reportType, filters));
  const rows = report?.results ?? [];
  const columns = rows[0] ? Object.keys(rows[0]) : [];

  return (
    <section className="space-y-6">
      <header>
        <Link
          className="text-sm font-medium text-blue-800 hover:underline"
          href={`${portalBase}/finance`}
        >
          ← Finance overview
        </Link>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950">
          {title}
        </h1>
      </header>

      <form
        className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 xl:grid-cols-3"
        onSubmit={(event) => {
          event.preventDefault();
          void load();
        }}
      >
        {filterFields.map(({ key, label }) => (
          <label className="grid gap-1 text-sm text-slate-700" key={key}>
            {label}
            <input
              className="rounded-md border border-slate-300 px-3 py-2"
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  [key]: event.target.value,
                }))
              }
              type={key === "date_from" || key === "date_to" ? "date" : "text"}
              value={filters[key] ?? ""}
            />
          </label>
        ))}
        <div className="flex items-end gap-3">
          <button
            className="rounded-md bg-blue-800 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            disabled={loading}
            type="submit"
          >
            Apply filters
          </button>
          <a
            className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-50"
            href={exportUrl}
          >
            Export CSV
          </a>
        </div>
      </form>

      {error && (
        <p className="rounded-md bg-red-50 p-4 text-red-800" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p role="status">Loading report…</p>
      ) : rows.length === 0 ? (
        <p className="rounded-xl border border-slate-200 bg-white p-5 text-slate-600">
          No records match these filters.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <p className="p-4 text-sm text-slate-600" role="status">
            {report?.count ?? 0} records
          </p>
          <table className="min-w-full border-collapse text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                {columns.map((column) => (
                  <th className="px-4 py-3 font-semibold" key={column}>
                    {column.replaceAll("_", " ")}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {columns.map((column) => (
                    <td
                      className="max-w-xs px-4 py-3 text-slate-800"
                      key={column}
                    >
                      {String(row[column] ?? "—")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
