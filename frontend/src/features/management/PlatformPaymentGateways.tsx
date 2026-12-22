"use client";

import { useEffect, useState } from "react";

import { ApiError } from "@/services/api";
import {
  getPlatformPaymentOverview,
  type PlatformPaymentOverview,
  type PlatformWebhookEvent,
  type PlatformWebhookStatus,
} from "@/services/platform-payments";
import {
  PlatformMetricCard,
  PlatformPageHeader,
  PlatformStatusPill,
} from "@/features/management/PlatformAdminUI";

const pageSize = 25;

const eventFilters: {
  value: PlatformWebhookStatus | "";
  label: string;
}[] = [
  { value: "", label: "All" },
  { value: "PROCESSED", label: "Processed" },
  { value: "RECEIVED", label: "Received" },
  { value: "REJECTED", label: "Rejected" },
];

function formatNaira(amount: string) {
  const [whole = "0", fraction = "00"] = amount.split(".");
  return `₦${new Intl.NumberFormat("en-NG").format(BigInt(whole))}.${fraction.padEnd(2, "0").slice(0, 2)}`;
}

function formatDateTime(value: string | null) {
  if (!value) return "Not yet processed";
  return new Intl.DateTimeFormat("en-NG", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Africa/Lagos",
  }).format(new Date(value));
}

function providerState(state: string) {
  switch (state) {
    case "SANDBOX_CONFIGURED":
      return { label: "Sandbox configured", tone: "green" as const };
    case "LIVE_KEY_BLOCKED":
      return { label: "Live key blocked", tone: "red" as const };
    case "KEY_FORMAT_REVIEW":
      return { label: "Configuration review required", tone: "amber" as const };
    case "NOT_CONFIGURED":
      return { label: "Credentials not configured", tone: "amber" as const };
    case "NOT_SELECTED":
      return { label: "Provider not selected", tone: "neutral" as const };
    default:
      return { label: "Not integrated", tone: "neutral" as const };
  }
}

function EventStatus({ status }: { status: PlatformWebhookStatus }) {
  const label = {
    RECEIVED: "Received",
    PROCESSED: "Processed",
    REJECTED: "Rejected",
  }[status];
  const tone = {
    RECEIVED: "amber",
    PROCESSED: "green",
    REJECTED: "red",
  }[status] as "amber" | "green" | "red";
  return <PlatformStatusPill tone={tone}>{label}</PlatformStatusPill>;
}

function ProviderCard({
  provider,
}: {
  provider: PlatformPaymentOverview["providers"][number];
}) {
  const state = providerState(provider.state);
  return (
    <article className="flex min-h-48 flex-col justify-between rounded-xl bg-white p-5 shadow-sm">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="font-semibold text-sv-ink">{provider.name}</h2>
            <p className="mt-1 text-xs leading-5 text-sv-muted">
              {provider.capability}
            </p>
          </div>
          <PlatformStatusPill tone={state.tone}>
            {state.label}
          </PlatformStatusPill>
        </div>
        <div className="mt-4 rounded-lg bg-sv-wash p-3 text-xs leading-5 text-sv-muted">
          <p>Environment: {provider.environment}</p>
          {provider.implemented && (
            <p>
              Live processing:{" "}
              {provider.live_processing_enabled ? "Enabled" : "Disabled"}
            </p>
          )}
        </div>
      </div>
      <button
        className="mt-4 min-h-9 cursor-not-allowed self-end rounded-lg bg-sv-canvas px-3 text-xs font-medium text-sv-muted"
        disabled
        title="Provider administration is not available in the backend."
        type="button"
      >
        Configure
      </button>
    </article>
  );
}

function EventDetails({
  event,
  onClose,
}: {
  event: PlatformWebhookEvent;
  onClose: () => void;
}) {
  useEffect(() => {
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        aria-labelledby="webhook-details-heading"
        aria-modal="true"
        className="w-full max-w-xl rounded-2xl bg-white p-6 shadow-2xl"
        role="dialog"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-sv-blue">
              Sanitized webhook record
            </p>
            <h2
              className="mt-1 text-lg font-semibold text-sv-ink"
              id="webhook-details-heading"
            >
              {event.event_type || "Webhook event"}
            </h2>
          </div>
          <button
            aria-label="Close webhook details"
            autoFocus
            className="rounded-md border border-slate-200 px-3 py-1.5 text-sm text-sv-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-sv-blue"
            onClick={onClose}
            type="button"
          >
            Close
          </button>
        </div>
        <dl className="mt-5 grid gap-3 sm:grid-cols-2">
          <Detail label="Event key" value={event.event_key} />
          <Detail label="Provider" value={event.provider} />
          <Detail
            label="Payment reference"
            value={event.reference || "Not recorded"}
          />
          <Detail
            label="Tenant school"
            value={event.school_name || "Unmatched"}
          />
          <Detail
            label="Signature"
            value={event.signature_valid ? "Valid" : "Invalid"}
          />
          <Detail label="Processing status" value={event.status} />
          <Detail label="Received" value={formatDateTime(event.received_at)} />
          <Detail
            label="Processed"
            value={formatDateTime(event.processed_at)}
          />
          <Detail
            label="Processing time"
            value={
              event.processing_time_ms === null
                ? "Not available"
                : `${event.processing_time_ms} ms`
            }
          />
        </dl>
        <p className="mt-4 rounded-lg bg-sv-canvas p-3 text-xs leading-5 text-sv-muted">
          Raw provider payloads and private payment data are not exposed in this
          platform view.
        </p>
      </section>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-lg bg-sv-canvas p-3">
      <dt className="text-xs text-sv-muted">{label}</dt>
      <dd className="mt-1 break-words text-sm font-medium text-sv-ink">
        {value}
      </dd>
    </div>
  );
}

export function PlatformPaymentGateways() {
  const [data, setData] = useState<PlatformPaymentOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<PlatformWebhookStatus | "">("");
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [selectedEvent, setSelectedEvent] =
    useState<PlatformWebhookEvent | null>(null);

  useEffect(() => {
    let active = true;
    void getPlatformPaymentOverview({ limit: pageSize, offset, search, status })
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
              : "Unable to load payment gateway overview.",
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [offset, reload, search, status]);

  const summary = data?.summary;
  const events = data?.events ?? [];
  const processingRate = summary?.webhook_processing_rate_24h;

  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-6">
      <PlatformPageHeader
        actions={
          <>
            <a
              className="inline-flex min-h-10 items-center rounded-lg bg-sv-wash px-4 py-2 text-sm font-medium text-sv-ink hover:opacity-90"
              href="#webhook-events"
            >
              Webhook logs
            </a>
            <button
              className="inline-flex min-h-10 cursor-not-allowed items-center rounded-lg bg-sv-navy px-4 py-2 text-sm font-medium text-white opacity-60"
              disabled
              title="The current providers do not expose a platform health-check endpoint."
              type="button"
            >
              Ping all gateways
            </button>
          </>
        }
        description="Monitor implemented payment integration configuration and verified webhook processing. Provider uptime and settlement rails without integrations are not reported as live."
        section="Payment Gateways"
        title="Payment Gateways & Routing"
      />

      {error && (
        <div
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-red-50 p-4 text-sm text-red-800"
          role="alert"
        >
          <span>{error}</span>
          <button
            className="rounded-md border border-red-200 px-3 py-1.5 font-medium"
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
        aria-label="Payment gateway metrics"
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        <PlatformMetricCard
          detail={
            summary
              ? "Paystack wallet top-ups are sandbox only; no other rail is integrated."
              : "Loading provider configuration..."
          }
          label="Supported payment rails"
          tone="green"
          value={
            loading || !summary
              ? "—"
              : `${summary.configured_rails} of ${summary.supported_rails} configured`
          }
        />
        <PlatformMetricCard
          detail={`${summary?.verified_deposits_24h_count ?? "—"} verified Paystack wallet deposits in the last 24 hours.`}
          label="24h verified deposit volume"
          tone="blue"
          value={
            loading || !summary
              ? "—"
              : formatNaira(summary.verified_deposits_24h_amount)
          }
        />
        <PlatformMetricCard
          detail={
            summary
              ? `${summary.processed_webhooks_24h_count} processed of ${summary.webhook_events_24h_count} received in the last 24 hours.`
              : "Loading webhook activity..."
          }
          label="Webhook processing rate"
          tone="green"
          value={
            loading || !summary
              ? "—"
              : processingRate == null
                ? "No events"
                : `${processingRate.toFixed(2)}%`
          }
        />
        <PlatformMetricCard
          detail="Provider API latency is not measured by the current integration."
          label="Median API latency"
          tone="amber"
          value="Not measured"
        />
      </section>

      <section
        aria-label="Payment provider integrations"
        className="grid gap-4 md:grid-cols-3"
      >
        {data?.providers.map((provider) => (
          <ProviderCard key={provider.key} provider={provider} />
        ))}
        {!data &&
          loading &&
          [0, 1, 2].map((item) => (
            <div
              aria-label="Loading provider integration"
              className="min-h-48 animate-pulse rounded-xl bg-white p-5 shadow-sm"
              key={item}
              role="status"
            />
          ))}
        {!data && !loading && (
          <p className="rounded-xl bg-white p-5 text-sm text-sv-muted shadow-sm">
            Provider configuration is unavailable.
          </p>
        )}
      </section>

      <section
        aria-labelledby="webhook-events-heading"
        className="overflow-hidden rounded-xl bg-white shadow-sm"
        id="webhook-events"
      >
        <div className="flex flex-col gap-4 border-b border-slate-100 p-5 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2
              className="font-semibold text-sv-ink"
              id="webhook-events-heading"
            >
              Recent gateway webhook events
            </h2>
            <p className="mt-1 text-xs text-sv-muted">
              Sanitized event metadata only; payloads are never returned.
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <label>
              <span className="sr-only">
                Search webhook ID, provider, event type, reference, or school
              </span>
              <input
                className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-sv-ink sm:w-72"
                onChange={(event) => {
                  setLoading(true);
                  setOffset(0);
                  setSearch(event.target.value);
                }}
                placeholder="Search ID, provider, event, or school..."
                type="search"
                value={search}
              />
            </label>
            <div
              aria-label="Filter webhook events by status"
              className="flex flex-wrap gap-1 rounded-lg bg-sv-canvas p-1"
              role="group"
            >
              {eventFilters.map((filter) => (
                <button
                  aria-pressed={status === filter.value}
                  className={`rounded-md px-2.5 py-1.5 text-xs font-medium ${
                    status === filter.value
                      ? "bg-sv-navy text-white"
                      : "text-sv-muted hover:text-sv-ink"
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
          </div>
        </div>

        {loading ? (
          <p className="p-6 text-sm text-sv-muted" role="status">
            Loading webhook events...
          </p>
        ) : !data ? (
          <p className="p-6 text-sm text-sv-muted">
            Webhook event records are unavailable.
          </p>
        ) : events.length === 0 ? (
          <p className="p-6 text-sm text-sv-muted">
            No webhook events match these filters.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <caption className="sr-only">
                Recent payment webhook events
              </caption>
              <thead className="bg-sv-wash text-xs text-sv-muted">
                <tr>
                  <th className="px-4 py-3 font-semibold" scope="col">
                    Event ID
                  </th>
                  <th className="px-4 py-3 font-semibold" scope="col">
                    Provider & type
                  </th>
                  <th className="px-4 py-3 font-semibold" scope="col">
                    Tenant school
                  </th>
                  <th className="px-4 py-3 font-semibold" scope="col">
                    Processing time
                  </th>
                  <th className="px-4 py-3 font-semibold" scope="col">
                    Status
                  </th>
                  <th
                    className="px-4 py-3 text-right font-semibold"
                    scope="col"
                  >
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {events.map((event) => (
                  <tr className="even:bg-sv-canvas/60" key={event.event_key}>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-sv-muted">
                      {event.event_key.slice(0, 12)}
                    </td>
                    <td className="px-4 py-3">
                      <span className="block font-medium text-sv-ink">
                        {event.provider}
                      </span>
                      <span className="text-xs text-sv-muted">
                        {event.event_type || "Unknown event type"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sv-ink">
                      {event.school_name || "Unmatched"}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-sv-muted">
                      {event.processing_time_ms === null
                        ? "—"
                        : `${event.processing_time_ms} ms`}
                    </td>
                    <td className="px-4 py-3">
                      <EventStatus status={event.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        className="font-medium text-sv-blue hover:underline"
                        onClick={() => setSelectedEvent(event)}
                        type="button"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!loading && data && data.pagination.count > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-3">
            <p className="text-sm text-sv-muted">
              Showing {offset + 1}-
              {Math.min(offset + events.length, data.pagination.count)} of{" "}
              {data.pagination.count} webhook events
            </p>
            <div className="flex gap-2">
              <button
                className="rounded-md border border-slate-200 px-3 py-1.5 text-sm disabled:opacity-50"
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
                className="rounded-md border border-slate-200 px-3 py-1.5 text-sm disabled:opacity-50"
                disabled={offset + events.length >= data.pagination.count}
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
        )}
      </section>

      {selectedEvent && (
        <EventDetails
          event={selectedEvent}
          onClose={() => setSelectedEvent(null)}
        />
      )}
    </section>
  );
}
