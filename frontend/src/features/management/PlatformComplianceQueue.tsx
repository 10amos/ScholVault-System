"use client";

import {
  DisabledPlatformAction,
  PlatformMetricCard,
  PlatformPageHeader,
  PlatformStatusPill,
  PlatformUnavailableNotice,
} from "@/features/management/PlatformAdminUI";

const missingKycData =
  "School KYC records, secure document storage, and platform review endpoints are not implemented.";

export function PlatformComplianceQueue() {
  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-6">
      <PlatformPageHeader
        actions={
          <DisabledPlatformAction reason="A global compliance audit export is not available.">
            Export audit log
          </DisabledPlatformAction>
        }
        description="Review school identity and settlement documentation before enabling live collections. Compliance records and review workflows are not currently available."
        section="Compliance & KYC"
        title="School Compliance & KYC Queue"
      />

      <PlatformUnavailableNotice title="No KYC workflow is available yet">
        The backend does not currently store school KYC filings or verification
        decisions. This screen intentionally does not infer a review status from
        a school&apos;s account status, or display sample identity and bank
        details.
        {` ${missingKycData}`}
      </PlatformUnavailableNotice>

      <section
        aria-label="School compliance metrics"
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        <PlatformMetricCard
          detail="No filing queue or review statuses are stored."
          label="Pending KYC reviews"
          tone="amber"
          value="Not tracked"
        />
        <PlatformMetricCard
          detail="KYC verification is not represented in school records."
          label="Verified schools"
          tone="green"
          value="Not tracked"
        />
        <PlatformMetricCard
          detail="No compliance hold workflow is available."
          label="Compliance holds"
          tone="red"
          value="Not tracked"
        />
        <PlatformMetricCard
          detail="Review events and service-level targets are not captured."
          label="Average SLA turnaround"
          tone="blue"
          value="Not measured"
        />
      </section>

      <section
        aria-labelledby="compliance-filings-heading"
        className="overflow-hidden rounded-xl bg-white shadow-sm"
      >
        <div className="flex flex-col gap-4 border-b border-slate-100 p-5 xl:flex-row xl:items-center xl:justify-between">
          <div>
            <h2
              className="font-semibold text-sv-ink"
              id="compliance-filings-heading"
            >
              Tenant compliance filings
            </h2>
            <p className="mt-1 text-xs text-sv-muted">
              Identity and settlement documents require a dedicated protected
              KYC data model before review can begin.
            </p>
          </div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <label>
              <span className="sr-only">Search school compliance filings</span>
              <input
                className="w-full cursor-not-allowed rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-sm text-sv-muted sm:w-72"
                disabled
                placeholder="Search school or filing..."
                type="search"
              />
            </label>
            <div
              aria-label="Compliance filing status filters"
              className="flex flex-wrap gap-1 rounded-lg bg-sv-canvas p-1"
              role="group"
            >
              {["All", "Pending", "On hold", "Verified"].map((filter) => (
                <button
                  className="cursor-not-allowed rounded-md px-2.5 py-1.5 text-xs font-medium text-sv-muted opacity-60"
                  disabled
                  key={filter}
                  title={missingKycData}
                  type="button"
                >
                  {filter}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">School compliance filings</caption>
            <thead className="bg-sv-wash text-xs text-sv-muted">
              <tr>
                <th className="px-4 py-3 font-semibold" scope="col">
                  School tenant
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  CAC RC number
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Director identity
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Settlement bank
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Review status
                </th>
                <th className="px-4 py-3 text-right font-semibold" scope="col">
                  Action
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td
                  className="px-4 py-12 text-center text-sm text-sv-muted"
                  colSpan={6}
                >
                  No compliance filing records are available. No identity,
                  company-registration, or bank-account information is loaded on
                  this screen.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-5 shadow-sm">
        <div>
          <h2 className="font-semibold text-sv-ink">Review actions</h2>
          <p className="mt-1 text-sm text-sv-muted">
            Document review and compliance holds are unavailable until a
            permissioned, audited KYC workflow is implemented.
          </p>
        </div>
        <PlatformStatusPill tone="amber">
          Actions unavailable
        </PlatformStatusPill>
        <DisabledPlatformAction reason={missingKycData}>
          Review filing
        </DisabledPlatformAction>
      </div>
    </section>
  );
}
