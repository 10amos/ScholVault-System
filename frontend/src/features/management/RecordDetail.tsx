"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, apiRequest, apiUrl } from "@/services/api";

type Props = {
  title: string;
  endpoint: string;
  invoiceActions?: boolean;
  downloadPdf?: boolean;
};

function printable(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  return String(value);
}

export function RecordDetail({
  title,
  endpoint,
  invoiceActions = false,
  downloadPdf = false,
}: Props) {
  const [record, setRecord] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fetchRecord = useCallback(async () => {
    return apiRequest<Record<string, unknown>>(endpoint);
  }, [endpoint]);

  const load = useCallback(async () => {
    try {
      setRecord(await fetchRecord());
      setError(null);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to load this record.",
      );
    }
  }, [fetchRecord]);

  useEffect(() => {
    let active = true;
    fetchRecord()
      .then((data) => {
        if (active) {
          setRecord(data);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load this record.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, [fetchRecord]);

  async function mutate(action: "issue" | "cancel") {
    setBusy(true);
    setError(null);
    try {
      await apiRequest(`${endpoint}${action}/`, { method: "POST", body: "{}" });
      await load();
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Unable to update this invoice.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (error && !record) {
    return <p className="rounded-lg bg-red-50 p-4 text-red-800" role="alert">{error}</p>;
  }
  if (!record) return <p role="status">Loading {title.toLowerCase()}…</p>;

  return (
    <section className="space-y-6">
      <div>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          ScholVault record
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          {title}
        </h1>
      </div>
      {error && <p className="rounded-lg bg-red-50 p-4 text-red-800" role="alert">{error}</p>}
      {(invoiceActions || downloadPdf) && (
        <div className="flex flex-wrap gap-3">
          <a
            className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700"
            href={apiUrl(`${endpoint}pdf/`)}
            rel="noreferrer"
            target="_blank"
          >
            Download PDF
          </a>
          {invoiceActions && record.status === "DRAFT" && (
            <button
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
              disabled={busy}
              onClick={() => void mutate("issue")}
              type="button"
            >
              Issue invoice
            </button>
          )}
          {invoiceActions &&
            record.status !== "CANCELLED" &&
            record.status !== "PAID" &&
            Number(record.amount_paid ?? 0) === 0 && (
              <button
                className="rounded-md border border-red-300 px-4 py-2 text-sm font-semibold text-red-700 disabled:opacity-60"
                disabled={busy}
                onClick={() => void mutate("cancel")}
                type="button"
              >
                Cancel invoice
              </button>
            )}
        </div>
      )}
      <dl className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-2">
        {Object.entries(record).map(([key, value]) => (
          <div className="min-w-0 border-b border-slate-100 pb-3" key={key}>
            <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {key.replaceAll("_", " ")}
            </dt>
            <dd className="mt-1 break-words whitespace-pre-wrap text-sm text-slate-900">
              {printable(value)}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
