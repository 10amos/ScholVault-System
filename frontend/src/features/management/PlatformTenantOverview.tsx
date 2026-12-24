"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getAvailableSchools,
  type SchoolOption,
} from "@/features/authentication/services/auth";

const statusLabels = {
  ACTIVE: "Active",
  INACTIVE: "Inactive",
  SUSPENDED: "Suspended",
} as const;

const statusStyles = {
  ACTIVE: "bg-emerald-100 text-emerald-800",
  INACTIVE: "bg-slate-100 text-slate-700",
  SUSPENDED: "bg-red-100 text-red-800",
} as const;

function formatCount(value: number) {
  return new Intl.NumberFormat("en-NG").format(value);
}

function schoolLocation(school: SchoolOption) {
  const cityState = [school.city, school.state].filter(Boolean).join(", ");
  return cityState || school.country || "Location not provided";
}

export function PlatformTenantOverview() {
  const [schools, setSchools] = useState<SchoolOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    void getAvailableSchools()
      .then((result) => {
        if (active) {
          setSchools(result);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load platform school data.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [reload]);

  const activeSchools = schools.filter((school) => school.status === "ACTIVE");
  const inactiveSchools = schools.filter(
    (school) => school.status === "INACTIVE",
  );
  const suspendedSchools = schools.filter(
    (school) => school.status === "SUSPENDED",
  );
  const metrics = [
    { label: "Total schools", value: schools.length },
    { label: "Active schools", value: activeSchools.length },
    { label: "Inactive schools", value: inactiveSchools.length },
    { label: "Suspended schools", value: suspendedSchools.length },
  ];

  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-7">
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
            Platform overview
          </p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-sv-ink">
            Super Admin Dashboard
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-sv-muted">
            Monitor ScholVault school tenants and switch to a school workspace
            when you need to manage school operations.
          </p>
        </div>
        <Link
          className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-lg bg-sv-navy px-5 py-2.5 text-sm font-semibold text-white hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue"
          href="/super-admin/schools/new"
        >
          Onboard a school
        </Link>
      </header>

      {error && (
        <div
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          <span>{error}</span>
          <button
            className="rounded-md border border-red-200 px-3 py-1.5 font-medium hover:bg-red-100"
            onClick={() => {
              setLoading(true);
              setReload((current) => current + 1);
            }}
            type="button"
          >
            Try again
          </button>
        </div>
      )}

      <div
        aria-label="School tenant summary"
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        {metrics.map((metric) => (
          <article
            className="rounded-xl bg-white p-5 shadow-sm"
            key={metric.label}
          >
            <h2 className="text-sm font-medium text-sv-muted">
              {metric.label}
            </h2>
            <p className="mt-3 text-3xl font-semibold tabular-nums text-sv-ink">
              {loading || error ? "—" : formatCount(metric.value)}
            </p>
          </article>
        ))}
      </div>

      <section className="overflow-hidden rounded-xl bg-white shadow-sm">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-lg font-semibold text-sv-ink">School tenants</h2>
          <p className="mt-1 text-sm text-sv-muted">
            Tenant registry and current school status.
          </p>
        </div>
        {loading ? (
          <p className="p-6 text-sm text-sv-muted" role="status">
            Loading school tenants…
          </p>
        ) : schools.length === 0 && !error ? (
          <p className="p-6 text-sm text-sv-muted">
            No school tenants have been created yet.
          </p>
        ) : schools.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">ScholVault school tenants</caption>
              <thead className="bg-sv-canvas text-xs uppercase text-sv-muted">
                <tr>
                  <th className="px-5 py-3 font-semibold" scope="col">
                    School
                  </th>
                  <th className="px-5 py-3 font-semibold" scope="col">
                    Location
                  </th>
                  <th className="px-5 py-3 font-semibold" scope="col">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {schools.map((school) => (
                  <tr className="text-sv-ink" key={school.id}>
                    <th className="px-5 py-4 text-left font-medium" scope="row">
                      <span className="block">{school.name}</span>
                      {school.school_code && (
                        <span className="mt-1 block text-xs text-sv-muted">
                          {school.school_code}
                        </span>
                      )}
                    </th>
                    <td className="px-5 py-4 text-sv-muted">
                      {schoolLocation(school)}
                    </td>
                    <td className="px-5 py-4">
                      {school.status ? (
                        <span
                          className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${statusStyles[school.status]}`}
                        >
                          {statusLabels[school.status]}
                        </span>
                      ) : (
                        <span className="text-sv-muted">Unknown</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </section>
  );
}
