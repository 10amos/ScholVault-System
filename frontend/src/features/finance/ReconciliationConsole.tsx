"use client";

import { useState } from "react";

import { ApiError, apiRequest } from "@/services/api";

type RunResult = {
  id: string;
  run_reference: string;
  total_provider_transactions: number;
  total_internal_transactions: number;
  matched_transactions: number;
  unmatched_transactions: number;
  discrepancies: number;
};

const EMPTY_PROVIDER_ROWS = `[
  {
    "reference": "SCHOLVAULT-PAYMENT-REFERENCE",
    "transaction_id": "PROVIDER-TRANSACTION-ID",
    "amount": "1000.00",
    "currency": "NGN",
    "status": "success"
  }
]`;

export function ReconciliationConsole() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [providerRows, setProviderRows] = useState(EMPTY_PROVIDER_ROWS);
  const [run, setRun] = useState<RunResult | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const providerTransactions: unknown = JSON.parse(providerRows);
      if (!Array.isArray(providerTransactions)) {
        setError("Provider statement data must be a JSON array.");
        return;
      }
      const result = await apiRequest<RunResult>(
        "/finance/reconciliation/run/",
        {
          method: "POST",
          body: JSON.stringify({
            start_date: startDate,
            end_date: endDate,
            provider_transactions: providerTransactions,
          }),
        },
      );
      setRun(result);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Enter valid JSON and try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="font-semibold text-slate-950">Run reconciliation</h2>
        <p className="mt-1 text-sm text-slate-600">
          Import a provider statement exported from the provider dashboard.
          Imported rows are treated as evidence for matching only and never
          change ledger postings.
        </p>
      </div>
      {error && (
        <p
          className="rounded-md bg-red-50 p-3 text-sm text-red-800"
          role="alert"
        >
          {error}
        </p>
      )}
      <form className="space-y-4" onSubmit={submit}>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="grid gap-1 text-sm text-slate-700">
            Start date
            <input
              className="rounded-md border border-slate-300 px-3 py-2"
              onChange={(event) => setStartDate(event.target.value)}
              required
              type="date"
              value={startDate}
            />
          </label>
          <label className="grid gap-1 text-sm text-slate-700">
            End date
            <input
              className="rounded-md border border-slate-300 px-3 py-2"
              onChange={(event) => setEndDate(event.target.value)}
              required
              type="date"
              value={endDate}
            />
          </label>
        </div>
        <label className="grid gap-1 text-sm text-slate-700">
          Provider transactions (JSON)
          <textarea
            className="min-h-48 rounded-md border border-slate-300 px-3 py-2 font-mono text-xs"
            onChange={(event) => setProviderRows(event.target.value)}
            required
            value={providerRows}
          />
        </label>
        <button
          className="rounded-md bg-blue-800 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          disabled={saving}
          type="submit"
        >
          {saving ? "Reconciling…" : "Run reconciliation"}
        </button>
      </form>
      {run && (
        <div
          className="rounded-lg bg-emerald-50 p-4 text-sm text-emerald-950"
          role="status"
        >
          <p className="font-semibold">Completed: {run.run_reference}</p>
          <p className="mt-1">
            Provider {run.total_provider_transactions} · Internal{" "}
            {run.total_internal_transactions} · Matched{" "}
            {run.matched_transactions} · Unmatched {run.unmatched_transactions}{" "}
            · Discrepancies {run.discrepancies}
          </p>
        </div>
      )}
    </section>
  );
}
