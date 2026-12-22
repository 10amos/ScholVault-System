"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getPlatformOverview,
  type PlatformOverviewResponse,
  type PlatformSchool,
  type PlatformSchoolStatus,
} from "@/services/platform";
import { useAuth } from "@/features/authentication/hooks/useAuth";

const dashboardPageSize = 5;
const directoryPageSize = 25;

const statusFilters: { value: PlatformSchoolStatus | ""; label: string }[] = [
  { value: "", label: "All" },
  { value: "ACTIVE", label: "Active" },
  { value: "INACTIVE", label: "Inactive" },
  { value: "SUSPENDED", label: "Suspended" },
];

const statusLabels: Record<PlatformSchoolStatus, string> = {
  ACTIVE: "Active",
  INACTIVE: "Inactive",
  SUSPENDED: "Suspended",
};

function formatCount(value: number) {
  return new Intl.NumberFormat("en-NG").format(value);
}

function locationForSchool(school: PlatformSchool) {
  const cityState = [school.city, school.state].filter(Boolean).join(", ");
  return cityState || school.country || "Location not provided";
}

function MetricIcon({ path, className }: { path: string; className: string }) {
  return (
    <span
      aria-hidden="true"
      className={`flex size-9 shrink-0 items-center justify-center rounded-lg ${className}`}
    >
      <svg className="size-5" fill="none" viewBox="0 0 24 24">
        <path
          d={path}
          stroke="currentColor"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth="1.7"
        />
      </svg>
    </span>
  );
}

function MetricCard({
  title,
  value,
  detail,
  icon,
  tone,
}: {
  title: string;
  value: string;
  detail: string;
  icon: string;
  tone: "blue" | "green" | "amber";
}) {
  const tones = {
    blue: "bg-blue-100 text-blue-900",
    green: "bg-emerald-100 text-emerald-900",
    amber: "bg-amber-100 text-amber-900",
  };

  return (
    <article className="flex min-h-36 flex-col justify-between gap-3 rounded-xl bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium text-sv-muted">{title}</h2>
        <MetricIcon className={tones[tone]} path={icon} />
      </div>
      <p className="text-2xl font-semibold tabular-nums text-sv-ink">{value}</p>
      <p className="text-xs leading-5 text-sv-muted">{detail}</p>
    </article>
  );
}

function StatusBadge({ status }: { status: PlatformSchool["status"] }) {
  const classes = {
    ACTIVE: "bg-emerald-100 text-emerald-900",
    INACTIVE: "bg-slate-100 text-slate-700",
    SUSPENDED: "bg-red-100 text-red-800",
  }[status];

  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${classes}`}
    >
      {statusLabels[status]}
    </span>
  );
}

function SchoolTable({
  schools,
  loading,
  hasLoadedData,
}: {
  schools: PlatformSchool[];
  loading: boolean;
  hasLoadedData: boolean;
}) {
  if (loading) {
    return (
      <p className="p-6 text-sm text-sv-muted" role="status">
        Loading school tenants...
      </p>
    );
  }
  if (!hasLoadedData) {
    return (
      <p className="p-6 text-sm text-sv-muted">
        School tenant records are unavailable.
      </p>
    );
  }
  if (schools.length === 0) {
    return (
      <p className="p-6 text-sm text-sv-muted">
        No school tenants match these filters.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">ScholVault school tenants</caption>
        <thead className="bg-sv-canvas text-xs uppercase text-sv-muted">
          <tr>
            <th className="px-4 py-3 font-semibold" scope="col">
              School tenant
            </th>
            <th className="px-4 py-3 font-semibold" scope="col">
              Primary channel
            </th>
            <th className="px-4 py-3 font-semibold" scope="col">
              Term volume
            </th>
            <th className="px-4 py-3 font-semibold" scope="col">
              Tenant status
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {schools.map((school) => (
            <tr className="text-sv-ink even:bg-sv-canvas/60" key={school.id}>
              <th className="px-4 py-3.5 text-left font-medium" scope="row">
                <span className="block">{school.name}</span>
                <span className="mt-1 block text-xs font-normal text-sv-muted">
                  {locationForSchool(school)} · {school.school_code}
                </span>
              </th>
              <td className="px-4 py-3.5 text-sm text-sv-muted">
                Not available
              </td>
              <td className="px-4 py-3.5 font-mono text-xs tabular-nums text-sv-muted">
                Not available
              </td>
              <td className="px-4 py-3.5">
                <StatusBadge status={school.status} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PlatformDashboard({
  directory = false,
}: {
  directory?: boolean;
}) {
  const { user } = useAuth();
  const [data, setData] = useState<PlatformOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<PlatformSchoolStatus | "">("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let active = true;
    void getPlatformOverview({
      limit: directory ? directoryPageSize : dashboardPageSize,
      offset,
      search,
      status,
    })
      .then((result) => {
        if (active) {
          setData(result);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load platform overview.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [directory, offset, reload, search, status]);

  const summary = data?.summary;
  const schools = data?.schools ?? [];
  const displayedCount = data?.pagination.count ?? 0;
  const pageSize = directory ? directoryPageSize : dashboardPageSize;
  const firstName = user?.first_name.trim();

  function updateSearch(value: string) {
    setLoading(true);
    setOffset(0);
    setSearch(value);
  }

  function updateStatus(value: PlatformSchoolStatus | "") {
    setLoading(true);
    setOffset(0);
    setStatus(value);
  }

  const filters = summary
    ? statusFilters.map((filter) => ({
        ...filter,
        count:
          filter.value === ""
            ? summary.total_schools
            : summary[
                filter.value === "ACTIVE"
                  ? "active_schools"
                  : filter.value === "INACTIVE"
                    ? "inactive_schools"
                    : "suspended_schools"
              ],
      }))
    : [];

  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-7">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-col gap-1">
          <nav aria-label="Breadcrumb" className="text-sm text-sv-muted">
            Platform Admin <span aria-hidden="true">›</span>{" "}
            <span className="text-sv-ink">
              {directory ? "Schools & tenants" : "Overview"}
            </span>
          </nav>
          <h1 className="text-2xl font-semibold tracking-tight text-sv-ink sm:text-3xl">
            {directory
              ? "Schools & tenants"
              : `Welcome back${firstName ? `, ${firstName}` : ""}`}
          </h1>
          <p className="max-w-3xl text-sm leading-6 text-sv-muted">
            {directory
              ? "Review school tenants and their current account status."
              : "Monitor the school network. Verified Paystack activity is available in Gateway & webhooks; payout, provider uptime, and KYC data are not currently exposed."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label
            className={`relative ${directory ? "w-full sm:w-64" : "hidden sm:block sm:w-64"}`}
          >
            <span className="sr-only">Search school tenants</span>
            <svg
              aria-hidden="true"
              className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-sv-muted"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle
                cx="11"
                cy="11"
                r="7"
                stroke="currentColor"
                strokeWidth="1.7"
              />
              <path
                d="m16 16 4 4"
                stroke="currentColor"
                strokeLinecap="round"
                strokeWidth="1.7"
              />
            </svg>
            <input
              className="w-full rounded-lg border-0 bg-sv-canvas py-2 pl-9 pr-3 text-sm text-sv-ink placeholder:text-sv-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-sv-blue"
              onChange={(event) => updateSearch(event.target.value)}
              placeholder="Search school tenants..."
              type="search"
              value={search}
            />
          </label>
          <Link
            className="inline-flex min-h-10 items-center justify-center rounded-lg bg-sv-navy px-4 py-2 text-sm font-medium text-white hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue"
            href="/super-admin/schools/new"
          >
            Add school
          </Link>
          {!directory && (
            <>
              <Link
                className="hidden rounded-lg bg-sv-wash px-3 py-2 text-sm font-medium text-sv-ink hover:opacity-90 sm:inline-flex"
                href="/super-admin/payment-gateways"
              >
                Gateway & webhooks
              </Link>
              <Link
                className="inline-flex min-h-10 items-center justify-center rounded-lg bg-sv-navy px-4 py-2 text-sm font-medium text-white hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue"
                href="/super-admin/schools"
              >
                View school directory
              </Link>
            </>
          )}
        </div>
      </div>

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

      {!directory && (
        <section
          aria-label="Platform metrics"
          className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        >
          <MetricCard
            detail={
              summary
                ? `${formatCount(summary.active_schools)} active of ${formatCount(summary.total_schools)} total schools`
                : "School registry totals"
            }
            icon="M3 20h18M5 20V9l7-6 7 6v11m-9 0v-6h4v6"
            title="School tenants"
            tone="blue"
            value={
              loading || !summary ? "—" : formatCount(summary.total_schools)
            }
          />
          <MetricCard
            detail="Platform-wide transaction volume is not exposed by the current API."
            icon="M4 20V10m5 10V4m5 16v-7m5 7V7"
            title="Gross platform volume"
            tone="green"
            value="Not available"
          />
          <MetricCard
            detail="KYC review status and filing counts are not currently available."
            icon="M12 3 5 6v5c0 4.5 2.9 8.3 7 10 4.1-1.7 7-5.5 7-10V6l-7-3z"
            title="Pending KYC reviews"
            tone="amber"
            value="Not available"
          />
          <MetricCard
            detail="Provider uptime is not exposed by the current API."
            icon="M3 20h18M5 20V9l7-6 7 6v11M9 20v-6h6v6"
            title="Payment gateway uptime"
            tone="blue"
            value="Not available"
          />
          <MetricCard
            detail="Payout batch status and amount are not exposed by the current API."
            icon="M3 20h18M5 20V9l7-6 7 6v11M9 20v-6h6v6"
            title="Today's payout batch"
            tone="blue"
            value="Not available"
          />
        </section>
      )}

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-3">
        <section className="flex min-w-0 flex-col gap-4 rounded-xl bg-white p-4 shadow-sm sm:p-6 lg:col-span-2">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div>
              <h2 className="font-semibold text-sv-ink">
                {directory
                  ? "All school tenants"
                  : "Tenant schools & platform activity"}
              </h2>
              <p className="mt-1 text-xs leading-5 text-sv-muted">
                Directory includes school profile basics only. Payment channel,
                settlement volume and KYC data are unavailable.
              </p>
            </div>
            <div
              aria-label="Filter schools by account status"
              className="flex flex-wrap items-center gap-1 rounded-lg bg-sv-canvas p-1"
              role="group"
            >
              {filters.map((filter) => (
                <button
                  aria-pressed={status === filter.value}
                  className={`rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-sv-blue ${
                    status === filter.value
                      ? "bg-sv-navy text-white"
                      : "text-sv-muted hover:text-sv-ink"
                  }`}
                  key={filter.value || "all"}
                  onClick={() => updateStatus(filter.value)}
                  type="button"
                >
                  {filter.label} ({formatCount(filter.count)})
                </button>
              ))}
            </div>
          </div>

          <SchoolTable
            hasLoadedData={data !== null}
            loading={loading}
            schools={schools}
          />

          {!loading && data && displayedCount > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
              <p className="text-sm text-sv-muted">
                Showing {offset + 1}-
                {Math.min(offset + schools.length, displayedCount)} of{" "}
                {formatCount(displayedCount)} school tenants
              </p>
              {directory ? (
                <div className="flex gap-2">
                  <button
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={offset === 0}
                    onClick={() => {
                      setLoading(true);
                      setOffset(Math.max(0, offset - pageSize));
                    }}
                    type="button"
                  >
                    Previous
                  </button>
                  <button
                    className="rounded-md border border-slate-300 px-3 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-50"
                    disabled={offset + schools.length >= displayedCount}
                    onClick={() => {
                      setLoading(true);
                      setOffset(offset + pageSize);
                    }}
                    type="button"
                  >
                    Next
                  </button>
                </div>
              ) : (
                <Link
                  className="text-sm font-medium text-sv-blue hover:underline"
                  href="/super-admin/schools"
                >
                  View full school directory
                </Link>
              )}
            </div>
          )}
        </section>

        <div className="flex flex-col gap-5">
          <section className="rounded-xl bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-semibold text-sv-ink">
                Gateway & payout health
              </h2>
              <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-medium text-amber-900">
                Unavailable
              </span>
            </div>
            <p className="mt-3 text-sm leading-6 text-sv-muted">
              Provider uptime, virtual-account status and settlement batches are
              not available through platform APIs. Sanitized Paystack webhook
              records are available in Gateway & webhooks.
            </p>
            <div className="mt-4 rounded-lg bg-sv-canvas p-3 text-xs leading-5 text-sv-muted">
              No live health or payout state is reported here.
            </div>
          </section>

          <section className="rounded-xl bg-white p-5 shadow-sm">
            <h2 className="font-semibold text-sv-ink">Platform governance</h2>
            <div className="mt-4 space-y-3">
              <div className="rounded-lg bg-sv-canvas p-4">
                <h3 className="text-sm font-semibold text-sv-ink">
                  School directory
                </h3>
                <p className="mt-1 text-xs leading-5 text-sv-muted">
                  Review each tenant&apos;s name, school code, location and
                  account status.
                </p>
                <Link
                  className="mt-3 inline-flex text-sm font-medium text-sv-blue hover:underline"
                  href="/super-admin/schools"
                >
                  Open tenant directory
                </Link>
              </div>
              <div className="rounded-lg bg-sv-canvas p-4">
                <h3 className="text-sm font-semibold text-sv-ink">
                  Tenant isolation
                </h3>
                <p className="mt-1 text-xs leading-5 text-sv-muted">
                  Student and ledger records are not included in this
                  platform-level overview.
                </p>
              </div>
              <div className="rounded-lg bg-amber-50 p-4">
                <h3 className="text-sm font-semibold text-amber-950">
                  KYC review
                </h3>
                <p className="mt-1 text-xs leading-5 text-amber-900">
                  KYC documents and review actions are not supported by the
                  current backend.
                </p>
              </div>
            </div>
          </section>
        </div>
      </div>
    </section>
  );
}
