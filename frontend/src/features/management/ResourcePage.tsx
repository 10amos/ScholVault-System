"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { ApiError, apiRequest } from "@/services/api";

type Row = Record<string, unknown> & { id?: string };

export type ResourceField = {
  key: string;
  label: string;
  type?:
    "text" | "email" | "date" | "number" | "textarea" | "boolean" | "select";
  required?: boolean;
  placeholder?: string;
  step?: string;
  min?: string;
  options?: Array<{ value: string; label: string; parentValue?: string }>;
  dependsOn?: string;
};

type ResourcePageProps = {
  title: string;
  description: string;
  endpoint: string;
  columns: Array<{ key: string; label: string }>;
  fields?: ResourceField[];
  createEndpoint?: string;
  detailPrefix?: string;
};

function getRows(payload: unknown): Row[] {
  if (Array.isArray(payload)) {
    return payload as Row[];
  }
  if (payload && typeof payload === "object" && "results" in payload) {
    const results = payload.results;
    return Array.isArray(results) ? (results as Row[]) : [];
  }
  return [];
}

function display(value: unknown) {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

export function ResourcePage({
  title,
  description,
  endpoint,
  columns,
  fields = [],
  createEndpoint = endpoint,
  detailPrefix,
}: ResourcePageProps) {
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [form, setForm] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    const fetchRows = async () => {
      const query = new URLSearchParams({
        limit: "25",
        offset: String(offset),
      });
      if (search.trim()) {
        query.set("search", search.trim());
      }
      const separator = endpoint.includes("?") ? "&" : "?";
      return apiRequest<unknown>(`${endpoint}${separator}${query.toString()}`);
    };
    fetchRows()
      .then((response) => {
        if (!active) return;
        const fetchedRows = getRows(response);
        setRows(fetchedRows);
        setTotal(
          response &&
            typeof response === "object" &&
            "count" in response &&
            typeof response.count === "number"
            ? response.count
            : fetchedRows.length,
        );
        setError(null);
      })
      .catch((caught: unknown) => {
        if (!active) return;
        setError(
          caught instanceof ApiError
            ? caught.message
            : "Unable to load records. Please try again.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [endpoint, offset, reload, search]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const payload: Record<string, unknown> = {};
      for (const field of fields) {
        const value = form[field.key]?.trim() ?? "";
        if (!value) {
          continue;
        }
        payload[field.key] =
          field.type === "textarea" ? JSON.parse(value) : value;
      }
      await apiRequest(createEndpoint, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setForm({});
      setMessage("Saved successfully.");
      setLoading(true);
      if (offset !== 0) setOffset(0);
      else setReload((current) => current + 1);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : caught instanceof SyntaxError
            ? "Enter valid JSON in structured fields."
            : "Unable to save this record.",
      );
    } finally {
      setSaving(false);
    }
  }

  function updateField(key: string, value: string) {
    setForm((current) => {
      const updated = { ...current, [key]: value };
      for (const field of fields) {
        if (field.dependsOn === key) {
          updated[field.key] = "";
        }
      }
      return updated;
    });
  }

  return (
    <section className="space-y-6">
      <div>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          ScholVault
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          {title}
        </h1>
        <p className="mt-2 max-w-3xl text-slate-600">{description}</p>
      </div>

      {fields.length > 0 && (
        <form
          className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 md:grid-cols-2"
          onSubmit={submit}
        >
          <h2 className="text-lg font-semibold text-slate-900 md:col-span-2">
            Add record
          </h2>
          {fields.map((field) => {
            const options = (field.options ?? []).filter(
              (option) =>
                !field.dependsOn ||
                option.parentValue === form[field.dependsOn],
            );
            return (
              <label
                className="grid gap-1 text-sm font-medium text-slate-700"
                key={field.key}
              >
                {field.label}
                {field.type === "textarea" ? (
                  <textarea
                    className="min-h-24 rounded-md border border-slate-300 px-3 py-2 font-normal"
                    placeholder={field.placeholder}
                    required={field.required}
                    value={form[field.key] ?? ""}
                    onChange={(event) =>
                      updateField(field.key, event.target.value)
                    }
                  />
                ) : field.type === "select" ? (
                  <select
                    className="rounded-md border border-slate-300 bg-white px-3 py-2 font-normal disabled:cursor-not-allowed disabled:bg-slate-100"
                    disabled={!options.length}
                    required={field.required}
                    value={form[field.key] ?? ""}
                    onChange={(event) =>
                      updateField(field.key, event.target.value)
                    }
                  >
                    <option value="">
                      {field.placeholder ??
                        `Select ${field.label.toLowerCase()}`}
                    </option>
                    {options.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                ) : field.type === "boolean" ? (
                  <input
                    checked={form[field.key] === "true"}
                    onChange={(event) =>
                      updateField(field.key, String(event.target.checked))
                    }
                    required={field.required}
                    type="checkbox"
                  />
                ) : (
                  <input
                    className="rounded-md border border-slate-300 px-3 py-2 font-normal"
                    min={field.min}
                    placeholder={field.placeholder}
                    required={field.required}
                    step={field.step}
                    type={field.type ?? "text"}
                    value={form[field.key] ?? ""}
                    onChange={(event) =>
                      updateField(field.key, event.target.value)
                    }
                  />
                )}
              </label>
            );
          })}
          <div className="flex items-center gap-3 md:col-span-2">
            <button
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60"
              disabled={saving}
              type="submit"
            >
              {saving ? "Saving…" : "Save"}
            </button>
            {message && (
              <p className="text-sm text-emerald-700" role="status">
                {message}
              </p>
            )}
          </div>
        </form>
      )}

      <div className="rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-lg font-semibold text-slate-900">Records</h2>
          <label className="text-sm text-slate-600">
            <span className="sr-only">Search records</span>
            <input
              className="w-full rounded-md border border-slate-300 px-3 py-2 sm:w-72"
              onChange={(event) => {
                setLoading(true);
                setSearch(event.target.value);
                setOffset(0);
              }}
              placeholder="Search…"
              value={search}
            />
          </label>
        </div>
        {error && (
          <p
            className="m-4 rounded-md bg-red-50 p-3 text-sm text-red-800"
            role="alert"
          >
            {error}
          </p>
        )}
        {loading ? (
          <p className="p-6 text-sm text-slate-600" role="status">
            Loading records…
          </p>
        ) : rows.length === 0 ? (
          <p className="p-6 text-sm text-slate-600">No records found.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-600">
                <tr>
                  {columns.map((column) => (
                    <th className="px-4 py-3 font-semibold" key={column.key}>
                      {column.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((row, index) => (
                  <tr className="text-slate-700" key={row.id ?? index}>
                    {columns.map((column) => (
                      <td className="max-w-sm px-4 py-3" key={column.key}>
                        {detailPrefix && row.id ? (
                          <Link
                            className="block truncate text-blue-800 hover:underline"
                            href={`${detailPrefix}${row.id}`}
                          >
                            {display(row[column.key])}
                          </Link>
                        ) : (
                          <span className="block truncate">
                            {display(row[column.key])}
                          </span>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!loading && total > 0 && (
          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3">
            <p className="text-sm text-slate-600">
              Showing {offset + 1}–{Math.min(offset + rows.length, total)} of{" "}
              {total}
            </p>
            <div className="flex gap-2">
              <button
                className="rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50"
                disabled={offset === 0}
                onClick={() => {
                  setLoading(true);
                  setOffset(Math.max(0, offset - 25));
                }}
                type="button"
              >
                Previous
              </button>
              <button
                className="rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50"
                disabled={offset + rows.length >= total}
                onClick={() => {
                  setLoading(true);
                  setOffset(offset + 25);
                }}
                type="button"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
