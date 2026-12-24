"use client";

import { useEffect, useRef, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getPlatformPaymentOverview,
  type PlatformPaymentOverview,
  type PlatformPaymentProvider,
  type PlatformWebhookEvent,
  type PlatformWebhookStatus,
} from "@/services/super-admin";

const pageSize = 25;

const webhookFilters: { value: PlatformWebhookStatus | ""; label: string }[] = [
  { value: "", label: "All events" },
  { value: "PROCESSED", label: "Processed" },
  { value: "REJECTED", label: "Rejected" },
  { value: "RECEIVED", label: "Received" },
];

const providerStateLabels = {
  NOT_SELECTED: "Not selected",
  NOT_CONFIGURED: "Not configured",
  LIVE_KEY_BLOCKED: "Live key blocked",
  SANDBOX_CONFIGURED: "Sandbox configured",
  KEY_FORMAT_REVIEW: "Configuration review",
  UNAVAILABLE: "Not integrated",
} as const;

const providerStateClasses = {
  NOT_SELECTED: "bg-slate-100 text-slate-700",
  NOT_CONFIGURED: "bg-amber-100 text-amber-900",
  LIVE_KEY_BLOCKED: "bg-red-100 text-red-800",
  SANDBOX_CONFIGURED: "bg-emerald-100 text-emerald-900",
  KEY_FORMAT_REVIEW: "bg-amber-100 text-amber-900",
  UNAVAILABLE: "bg-slate-100 text-slate-700",
} as const;

const eventStatusClasses = {
  RECEIVED: "bg-blue-100 text-blue-900",
  PROCESSED: "bg-emerald-100 text-emerald-900",
  REJECTED: "bg-red-100 text-red-800",
} as const;

function formatNaira(value: string) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) {
    return "Not available";
  }
  return new Intl.NumberFormat("en-NG", {
    style: "currency",
    currency: "NGN",
    maximumFractionDigits: 2,
  }).format(amount);
}

function formatDate(value: string | null) {
  if (!value) {
    return "Not recorded";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Not recorded";
  }
  return new Intl.DateTimeFormat("en-NG", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Africa/Lagos",
  }).format(date);
}

function ProviderDetailsDialog({
  provider,
  onClose,
}: {
  provider: PlatformPaymentProvider | null;
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    if (provider && !dialog.open) {
      dialog.showModal();
    } else if (!provider && dialog.open) {
      dialog.close();
    }
  }, [provider]);

  return (
    <dialog
      aria-labelledby="provider-details-title"
      className="fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none overflow-auto bg-transparent p-4 backdrop:bg-slate-950/50"
      onClose={onClose}
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
      ref={dialogRef}
    >
      {provider && (
        <section className="mx-auto mt-[10vh] w-full max-w-lg rounded-xl bg-white p-6 text-sv-ink shadow-xl">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">
                Gateway configuration
              </p>
              <h2
                className="mt-1 text-xl font-semibold"
                id="provider-details-title"
              >
                {provider.name}
              </h2>
            </div>
            <button
              aria-label="Close gateway details"
              className="rounded-md px-2 py-1 text-slate-500 hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
              onClick={onClose}
              type="button"
            >
              Close
            </button>
          </div>
          <dl className="mt-5 space-y-3 rounded-lg bg-sv-canvas p-4 text-sm">
            <div className="flex justify-between gap-4">
              <dt className="text-sv-muted">Status</dt>
              <dd className="text-right font-medium">
                {providerStateLabels[provider.state]}
              </dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-sv-muted">Environment</dt>
              <dd className="text-right font-medium">{provider.environment}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-sv-muted">Capability</dt>
              <dd className="text-right font-medium">{provider.capability}</dd>
            </div>
            <div className="flex justify-between gap-4">
              <dt className="text-sv-muted">Live-mode config flag</dt>
              <dd className="text-right font-medium">
                {provider.live_processing_enabled
                  ? "Enabled (adapter blocks live)"
                  : "Disabled"}
              </dd>
            </div>
          </dl>
          <p className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm leading-6 text-amber-950">
            Provider credentials are deployment-managed and never shown or
            changed here. Both supported sandbox adapters reject live processing
            regardless of this configuration flag.
          </p>
        </section>
      )}
    </dialog>
  );
}

function WebhookDetailsDialog({
  event,
  onClose,
}: {
  event: PlatformWebhookEvent | null;
  onClose: () => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    if (event && !dialog.open) {
      dialog.showModal();
    } else if (!event && dialog.open) {
      dialog.close();
    }
  }, [event]);

  return (
    <dialog
      aria-labelledby="webhook-details-title"
      className="fixed inset-0 m-0 h-dvh max-h-none w-screen max-w-none overflow-auto bg-transparent p-4 backdrop:bg-slate-950/50"
      onClose={onClose}
      onClick={(clickEvent) => {
        if (clickEvent.target === clickEvent.currentTarget) {
          onClose();
        }
      }}
      ref={dialogRef}
    >
      {event && (
        <section className="mx-auto mt-[10vh] w-full max-w-lg rounded-xl bg-white p-6 text-sv-ink shadow-xl">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">
                Sanitized webhook record
              </p>
              <h2
                className="mt-1 text-xl font-semibold"
                id="webhook-details-title"
              >
                Event details
              </h2>
            </div>
            <button
              aria-label="Close webhook details"
              className="rounded-md px-2 py-1 text-slate-500 hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
              onClick={onClose}
              type="button"
            >
              Close
            </button>
          </div>
          <dl className="mt-5 grid gap-3 rounded-lg bg-sv-canvas p-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-sv-muted">Event ID</dt>
              <dd className="mt-1 break-all font-mono">{event.event_key}</dd>
            </div>
            <div>
              <dt className="text-sv-muted">Provider / event</dt>
              <dd className="mt-1">
                {event.provider} · {event.event_type || "Unspecified"}
              </dd>
            </div>
            <div>
              <dt className="text-sv-muted">Payment reference</dt>
              <dd className="mt-1 break-all font-mono">
                {event.reference || "Not linked"}
              </dd>
            </div>
            <div>
              <dt className="text-sv-muted">School</dt>
              <dd className="mt-1">{event.school_name ?? "Not matched"}</dd>
            </div>
            <div>
              <dt className="text-sv-muted">Signature</dt>
              <dd className="mt-1">
                {event.signature_valid ? "Verified" : "Invalid"}
              </dd>
            </div>
            <div>
              <dt className="text-sv-muted">Status</dt>
              <dd className="mt-1">{event.status}</dd>
            </div>
            <div>
              <dt className="text-sv-muted">Received</dt>
              <dd className="mt-1">{formatDate(event.received_at)}</dd>
            </div>
            <div>
              <dt className="text-sv-muted">Processed</dt>
              <dd className="mt-1">{formatDate(event.processed_at)}</dd>
            </div>
            <div>
              <dt className="text-sv-muted">Processing time</dt>
              <dd className="mt-1">
                {event.processing_time_ms === null
                  ? "Not measured"
                  : `${event.processing_time_ms} ms`}
              </dd>
            </div>
          </dl>
          <p className="mt-4 text-xs leading-5 text-sv-muted">
            Raw webhook payloads and provider error details are intentionally
            excluded from this platform view.
          </p>
        </section>
      )}
    </dialog>
  );
}

export function PlatformPaymentGateways() {
  const [overview, setOverview] = useState<PlatformPaymentOverview | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<PlatformWebhookStatus | "">("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [selectedProvider, setSelectedProvider] =
    useState<PlatformPaymentProvider | null>(null);
  const [selectedEvent, setSelectedEvent] =
    useState<PlatformWebhookEvent | null>(null);

  useEffect(() => {
    let active = true;
    void getPlatformPaymentOverview({
      limit: pageSize,
      offset,
      search,
      status,
    })
      .then((data) => {
        if (active) {
          setOverview(data);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught.message
              : "Unable to load payment gateway data.",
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
  }, [offset, reload, search, status]);

  const summary = overview?.summary;
  const events = overview?.events ?? [];
  const count = overview?.pagination.count ?? 0;
  const readySummary = !loading && !error ? summary : undefined;
  const metrics = [
    {
      label: "Configured supported rails",
      value: readySummary
        ? `${readySummary.configured_rails} of ${readySummary.supported_rails}`
        : "—",
      detail: "Paystack and Flutterwave are sandbox-only.",
    },
    {
      label: "Verified deposits · 24h",
      value: readySummary
        ? formatNaira(readySummary.verified_deposits_24h_amount)
        : "—",
      detail: readySummary
        ? `${readySummary.verified_deposits_24h_count} verified transactions`
        : "Verified backend records only",
    },
    {
      label: "Webhook processing · 24h",
      value:
        readySummary && readySummary.webhook_processing_rate_24h !== null
          ? `${readySummary.webhook_processing_rate_24h}%`
          : "—",
      detail: readySummary
        ? `${readySummary.processed_webhooks_24h_count} processed · ${readySummary.rejected_webhooks_24h_count} rejected`
        : "No estimated values",
    },
    {
      label: "Provider API latency",
      value:
        readySummary && readySummary.provider_api_latency_ms !== null
          ? `${readySummary.provider_api_latency_ms} ms`
          : "Not measured",
      detail: "No gateway health probe is currently available.",
    },
  ];

  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-7">
      <header className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <nav aria-label="Breadcrumb" className="text-sm text-sv-muted">
            <span>Platform Admin</span>
            <span aria-hidden="true"> / </span>
            <span className="text-sv-ink">Payment Gateways</span>
          </nav>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-sv-ink">
            Payment Gateways &amp; Routing
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-sv-muted">
            Review the supported provider configuration and verified webhook
            activity. Credentials and live payment controls are not exposed.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            className="inline-flex min-h-10 items-center rounded-lg bg-white px-4 py-2 text-sm font-medium text-sv-ink shadow-sm hover:bg-sv-canvas focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
            href="#webhook-events"
          >
            Webhook Logs
          </a>
          <button
            className="inline-flex min-h-10 items-center rounded-lg bg-sv-navy px-4 py-2 text-sm font-medium text-white hover:opacity-90 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:cursor-wait disabled:opacity-60"
            disabled={loading}
            onClick={() => {
              setLoading(true);
              setReload((current) => current + 1);
            }}
            type="button"
          >
            {loading ? "Refreshing…" : "Refresh gateway data"}
          </button>
        </div>
      </header>

      <aside
        className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950"
        role="note"
      >
        Paystack and Flutterwave sandbox deposits are supported. Live processing
        is disabled; Providus virtual accounts and NIBSS settlement are not
        integrated.
      </aside>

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

      <section
        aria-label="Gateway metrics"
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        {metrics.map((metric) => (
          <article
            className="flex min-h-36 flex-col justify-between gap-3 rounded-xl bg-white p-5 shadow-sm"
            key={metric.label}
          >
            <h2 className="text-sm font-medium text-sv-muted">
              {metric.label}
            </h2>
            <p className="text-2xl font-semibold tabular-nums text-sv-ink">
              {metric.value}
            </p>
            <p className="text-xs leading-5 text-sv-muted">{metric.detail}</p>
          </article>
        ))}
      </section>

      <section
        aria-label="Configured payment gateways"
        className="grid gap-4 lg:grid-cols-3"
      >
        {loading && !overview ? (
          <p
            className="rounded-xl bg-white p-6 text-sm text-sv-muted"
            role="status"
          >
            Loading provider status…
          </p>
        ) : (
          (overview?.providers ?? []).map((provider) => (
            <article
              className="flex flex-col justify-between gap-5 rounded-xl bg-white p-5 shadow-sm"
              key={provider.key}
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-sv-ink">
                      {provider.name}
                    </h2>
                    <p className="mt-1 text-sm text-sv-muted">
                      {provider.capability}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-medium ${providerStateClasses[provider.state]}`}
                  >
                    {providerStateLabels[provider.state]}
                  </span>
                </div>
                <dl className="mt-5 space-y-2 rounded-lg bg-sv-canvas p-4 text-sm">
                  <div className="flex justify-between gap-3">
                    <dt className="text-sv-muted">Environment</dt>
                    <dd className="text-right font-medium">
                      {provider.environment}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-sv-muted">Integration</dt>
                    <dd className="text-right font-medium">
                      {provider.implemented ? "Available" : "Unavailable"}
                    </dd>
                  </div>
                </dl>
              </div>
              <button
                className="self-end rounded-md bg-sv-canvas px-3 py-2 text-sm font-medium text-sv-ink hover:bg-slate-200 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
                onClick={() => setSelectedProvider(provider)}
                type="button"
              >
                View configuration
              </button>
            </article>
          ))
        )}
      </section>

      <section
        aria-labelledby="webhook-events-title"
        className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
        id="webhook-events"
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2
              className="text-lg font-semibold text-sv-ink"
              id="webhook-events-title"
            >
              Recent gateway webhook deliveries
            </h2>
            <p className="mt-1 text-sm text-sv-muted">
              Sanitized provider events recorded by the backend.
            </p>
          </div>
          <label className="w-full sm:max-w-sm">
            <span className="sr-only">
              Search webhook ID, provider, reference, or school
            </span>
            <input
              className="min-h-10 w-full rounded-lg border-0 bg-sv-canvas px-3 py-2 text-sm text-sv-ink placeholder:text-sv-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
              onChange={(event) => {
                setLoading(true);
                setOffset(0);
                setSearch(event.target.value);
              }}
              placeholder="Search ID, provider, reference, or school…"
              type="search"
              value={search}
            />
          </label>
        </div>

        <div
          aria-label="Filter webhook events"
          className="flex flex-wrap gap-2"
          role="group"
        >
          {webhookFilters.map((filter) => (
            <button
              aria-pressed={status === filter.value}
              className={`rounded-md px-3 py-2 text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 ${
                status === filter.value
                  ? "bg-sv-navy text-white"
                  : "bg-sv-canvas text-sv-muted hover:text-sv-ink"
              }`}
              key={filter.value || "all"}
              onClick={() => {
                setLoading(true);
                setOffset(0);
                setStatus(filter.value);
              }}
              type="button"
            >
              {filter.label}
            </button>
          ))}
        </div>

        <div className="overflow-x-auto rounded-lg">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">
              Recent sanitized gateway webhook events
            </caption>
            <thead className="bg-sv-canvas text-xs uppercase text-sv-muted">
              <tr>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Event ID
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Provider &amp; type
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  School
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Latency
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Status
                </th>
                <th className="px-4 py-3 text-right font-semibold" scope="col">
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td
                    className="px-4 py-8 text-center text-sv-muted"
                    colSpan={6}
                  >
                    Loading webhook events…
                  </td>
                </tr>
              ) : events.length === 0 ? (
                <tr>
                  <td
                    className="px-4 py-8 text-center text-sv-muted"
                    colSpan={6}
                  >
                    {error
                      ? "Webhook events could not be loaded."
                      : "No webhook events match these filters."}
                  </td>
                </tr>
              ) : (
                events.map((event) => (
                  <tr
                    className="text-sv-ink even:bg-sv-canvas/50"
                    key={event.event_key}
                  >
                    <td className="max-w-44 break-all px-4 py-3.5 font-mono text-xs">
                      {event.event_key}
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="block font-medium">
                        {event.provider}
                      </span>
                      <span className="mt-1 block text-xs text-sv-muted">
                        {event.event_type || "Unspecified"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      {event.school_name ?? "Not matched"}
                    </td>
                    <td className="px-4 py-3.5 font-mono text-xs tabular-nums">
                      {event.processing_time_ms === null
                        ? "—"
                        : `${event.processing_time_ms} ms`}
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-1 text-xs font-medium ${eventStatusClasses[event.status]}`}
                      >
                        {event.status}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <button
                        className="rounded-md bg-sv-canvas px-2.5 py-1.5 text-xs font-medium text-sv-ink hover:bg-slate-200 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600"
                        onClick={() => setSelectedEvent(event)}
                        type="button"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
          <p className="text-sv-muted">
            {loading
              ? "Loading results…"
              : `${count === 0 ? 0 : offset + 1}–${Math.min(offset + events.length, count)} of ${count} events`}
          </p>
          <div className="flex gap-2">
            <button
              className="rounded-md border border-slate-200 px-3 py-2 text-sv-ink disabled:cursor-not-allowed disabled:opacity-50"
              disabled={loading || offset === 0}
              onClick={() => {
                setLoading(true);
                setOffset(Math.max(0, offset - pageSize));
              }}
              type="button"
            >
              Previous
            </button>
            <button
              className="rounded-md border border-slate-200 px-3 py-2 text-sv-ink disabled:cursor-not-allowed disabled:opacity-50"
              disabled={loading || offset + events.length >= count}
              onClick={() => {
                setLoading(true);
                setOffset(offset + pageSize);
              }}
              type="button"
            >
              Next
            </button>
          </div>
        </div>
      </section>

      <ProviderDetailsDialog
        onClose={() => setSelectedProvider(null)}
        provider={selectedProvider}
      />
      <WebhookDetailsDialog
        event={selectedEvent}
        onClose={() => setSelectedEvent(null)}
      />
    </section>
  );
}
