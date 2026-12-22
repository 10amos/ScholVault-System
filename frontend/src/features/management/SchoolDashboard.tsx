"use client";

import { useEffect, useState } from "react";

import { ApiError, apiRequest } from "@/services/api";

type DashboardData = {
  school: { name: string };
  counts: Record<string, number | string>;
  active_academic_session: { name: string } | null;
  current_term: { name: string } | null;
  recent_activity: Array<{
    id: string;
    action: string;
    entity_type: string;
    created_at: string;
    user: string | null;
  }>;
};

export function SchoolDashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void apiRequest<DashboardData>("/schools/dashboard/")
      .then((result) => {
        if (active) setData(result);
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load the school dashboard.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <p role="status">Loading school dashboard…</p>;
  }
  if (error || !data) {
    return (
      <p className="rounded-lg bg-red-50 p-4 text-red-800" role="alert">
        {error ?? "Dashboard data is unavailable."}
      </p>
    );
  }

  const cards = [
    ["Students", data.counts.students],
    ["Parents", data.counts.parents],
    ["Teachers", data.counts.teachers],
    ["Invoices", data.counts.invoices],
    ["Outstanding invoices", data.counts.outstanding_invoices],
    ["Outstanding balance", data.counts.outstanding_balance],
  ];

  return (
    <section className="space-y-8">
      <div>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
          School overview
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
          {data.school.name}
        </h1>
        <p className="mt-2 text-slate-600">
          {data.active_academic_session?.name ?? "No active academic session"}
          {" · "}
          {data.current_term?.name ?? "No current term"}
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {cards.map(([label, value]) => (
          <article
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
            key={label}
          >
            <h2 className="text-sm font-medium text-slate-500">{label}</h2>
            <p className="mt-3 text-3xl font-semibold text-slate-950">
              {String(value ?? 0)}
            </p>
          </article>
        ))}
      </div>
      <section className="rounded-xl border border-slate-200 bg-white">
        <h2 className="border-b border-slate-200 px-5 py-4 text-lg font-semibold">
          Recent administrative activity
        </h2>
        {data.recent_activity.length === 0 ? (
          <p className="p-5 text-sm text-slate-600">No activity recorded yet.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {data.recent_activity.map((event) => (
              <li className="flex flex-wrap justify-between gap-2 px-5 py-4" key={event.id}>
                <span className="text-slate-800">
                  {event.action} · {event.entity_type}
                  {event.user ? ` · ${event.user}` : ""}
                </span>
                <time className="text-sm text-slate-500">
                  {new Date(event.created_at).toLocaleString()}
                </time>
              </li>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}
