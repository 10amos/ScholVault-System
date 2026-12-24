import { PlatformUnavailablePage } from "@/features/management/PlatformUnavailablePage";

export const instant = false;

export default function SettlementBatchesPage() {
  return (
    <PlatformUnavailablePage
      columns={[
        "Batch reference",
        "Window",
        "Schools",
        "Net payout",
        "Status",
        "Action",
      ]}
      dependencies={[
        "There is no settlement-batch model or platform settlement API in the current backend.",
        "NIBSS and other payout rails are not integrated; the existing Paystack integration is sandbox-only and does not disburse school funds.",
        "Batch release requires approved funds custody and settlement arrangements, provider confirmation, reconciliation, idempotency, and audit controls.",
      ]}
      dependencyTitle="Settlement batch processing is not configured"
      description="Review multi-school payout batches when an approved settlement service and backend records are available."
      emptyDescription="No settlement-batch endpoint or payout records are available. No estimated amounts, school splits, or payout statuses are shown."
      emptyTitle="Settlement batch records are unavailable"
      exportLabel="Export Batch CSV"
      filters={["All", "Scheduled", "Settled"]}
      metrics={[
        {
          label: "Today's payout batch",
          detail: "No batch schedule or amount is supplied by the backend.",
        },
        {
          label: "Settled this week",
          detail: "No provider-confirmed settlement records are available.",
        },
        {
          label: "Platform fee retained",
          detail: "No settlement fee calculation is available.",
        },
        {
          label: "Held / failed payouts",
          detail: "No settlement attempt history is available.",
        },
      ]}
      primaryActionLabel="Release Scheduled Batch"
      searchPlaceholder="Search batch reference or rail…"
      tableDescription="Backend-confirmed disbursement batches only."
      tableTitle="Disbursement batches"
      title="Multi-School Settlement Batches"
    />
  );
}
