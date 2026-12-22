"use client";

import {
  DisabledPlatformAction,
  PlatformMetricCard,
  PlatformPageHeader,
  PlatformStatusPill,
  PlatformUnavailableNotice,
} from "@/features/management/PlatformAdminUI";

const missingBatchData =
  "Cross-school payout batches, release controls, and settlement exports are not implemented by the backend.";

export function PlatformSettlementBatches() {
  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-6">
      <PlatformPageHeader
        actions={
          <>
            <DisabledPlatformAction reason={missingBatchData}>
              Export batch CSV
            </DisabledPlatformAction>
            <DisabledPlatformAction reason={missingBatchData}>
              Release scheduled batch
            </DisabledPlatformAction>
          </>
        }
        description="Review planned multi-school payout activity. This workspace is read-only until payout batch processing and provider settlement integrations are implemented."
        section="Settlement Batches"
        title="Multi-School Settlement Batches"
      />

      <PlatformUnavailableNotice title="Payout batch tracking is not available">
        The platform currently has no cross-school payout batch records or
        release workflow. Existing school-level reconciliation compares provider
        statements with payment intents; it does not create, schedule, or
        release payouts. No payout values or batch references are shown here.
      </PlatformUnavailableNotice>

      <section
        aria-label="Settlement batch metrics"
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        <PlatformMetricCard
          detail="No batch schedule or provider settlement feed is available."
          label="Today's payout batch"
          tone="blue"
          value="Not available"
        />
        <PlatformMetricCard
          detail="Cross-school payout history is not tracked."
          label="Settled this week"
          tone="green"
          value="Not available"
        />
        <PlatformMetricCard
          detail="Platform fee and school settlement calculations are not exposed as batch totals."
          label="Platform fee retained"
          tone="blue"
          value="Not available"
        />
        <PlatformMetricCard
          detail="Held or failed payout batch records are not tracked."
          label="Held / failed payouts"
          tone="amber"
          value="Not available"
        />
      </section>

      <section
        aria-labelledby="settlement-batches-heading"
        className="overflow-hidden rounded-xl bg-white shadow-sm"
      >
        <div className="flex flex-col gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2
              className="font-semibold text-sv-ink"
              id="settlement-batches-heading"
            >
              Disbursement batches
            </h2>
            <p className="mt-1 text-xs text-sv-muted">
              No cross-school payout batch data source is configured.
            </p>
          </div>
          <PlatformStatusPill tone="amber">
            Batch tracking unavailable
          </PlatformStatusPill>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">Platform settlement batches</caption>
            <thead className="bg-sv-wash text-xs text-sv-muted">
              <tr>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Batch reference
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Window
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Schools
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Net payout
                </th>
                <th className="px-4 py-3 font-semibold" scope="col">
                  Status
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
                  No settlement batch records are available. Payout batches will
                  appear here after the backend workflow and provider
                  integration are implemented.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <p className="text-xs leading-5 text-sv-muted">
        School settlement payables are ledger liabilities and are not the same
        as a completed bank payout. This screen does not treat them as settled
        funds.
      </p>
    </section>
  );
}
