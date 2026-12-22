import type { ReactNode } from "react";

type MetricTone = "blue" | "green" | "amber" | "red";

const metricTones: Record<MetricTone, string> = {
  blue: "bg-blue-100 text-blue-900",
  green: "bg-emerald-100 text-emerald-900",
  amber: "bg-amber-100 text-amber-900",
  red: "bg-red-100 text-red-900",
};

function metricIcon(label: string) {
  const value = label.toLowerCase();
  if (value.includes("kyc") || value.includes("compliance")) {
    return "M12 3 5 6v5c0 4.5 2.9 8.3 7 10 4.1-1.7 7-5.5 7-10V6l-7-3z";
  }
  if (
    value.includes("settlement") ||
    value.includes("payout") ||
    value.includes("disbursement")
  ) {
    return "M3 20h18M5 20V9l7-6 7 6v11M9 20v-6h6v6";
  }
  if (value.includes("webhook") || value.includes("gateway")) {
    return "M7 7h3V4m7 13h3v3m-9-8h5m-8 1a5 5 0 0 1 8-4l1 1m2 3a5 5 0 0 1-8 4l-1-1";
  }
  if (value.includes("latency") || value.includes("sla")) {
    return "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm0 5v4l3 2";
  }
  if (value.includes("volume") || value.includes("fee")) {
    return "M4 20V10m5 10V4m5 16v-7m5 7V7";
  }
  return "M3 20h18M5 20V9l7-6 7 6v11m-9 0v-6h4v6";
}

export function PlatformPageHeader({
  section,
  title,
  description,
  actions,
}: {
  section: string;
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
      <div>
        <nav aria-label="Breadcrumb" className="text-sm text-sv-muted">
          Platform Admin <span aria-hidden="true">›</span>{" "}
          <span className="text-sv-ink">{section}</span>
        </nav>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-sv-ink sm:text-3xl">
          {title}
        </h1>
        <p className="mt-1 max-w-3xl text-sm leading-6 text-sv-muted">
          {description}
        </p>
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
      )}
    </div>
  );
}

export function PlatformMetricCard({
  label,
  value,
  detail,
  tone = "blue",
}: {
  label: string;
  value: string;
  detail: string;
  tone?: MetricTone;
}) {
  return (
    <article className="flex min-h-36 flex-col justify-between gap-3 rounded-xl bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <h2 className="text-sm font-medium text-sv-muted">{label}</h2>
        <span
          aria-hidden="true"
          className={`flex size-8 shrink-0 items-center justify-center rounded-lg ${metricTones[tone]}`}
        >
          <svg className="size-4" fill="none" viewBox="0 0 24 24">
            <path
              d={metricIcon(label)}
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.7"
            />
          </svg>
        </span>
      </div>
      <p className="text-2xl font-semibold tabular-nums text-sv-ink">{value}</p>
      <p className="text-xs leading-5 text-sv-muted">{detail}</p>
    </article>
  );
}

export function PlatformStatusPill({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "green" | "amber" | "red" | "blue";
}) {
  const classes = {
    neutral: "bg-slate-100 text-slate-800",
    green: "bg-emerald-100 text-emerald-900",
    amber: "bg-amber-100 text-amber-900",
    red: "bg-red-100 text-red-900",
    blue: "bg-blue-100 text-blue-900",
  };
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-medium ${classes[tone]}`}
    >
      {children}
    </span>
  );
}

export function PlatformUnavailableNotice({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <aside
      className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950"
      role="note"
    >
      <h2 className="font-semibold">{title}</h2>
      <div className="mt-1 leading-6 text-amber-900">{children}</div>
    </aside>
  );
}

export function DisabledPlatformAction({
  children,
  reason,
}: {
  children: ReactNode;
  reason: string;
}) {
  return (
    <button
      className="inline-flex min-h-10 cursor-not-allowed items-center justify-center rounded-lg border border-slate-200 bg-slate-100 px-4 py-2 text-sm font-medium text-slate-500"
      disabled
      title={reason}
      type="button"
    >
      {children}
    </button>
  );
}
