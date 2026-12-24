import { PlatformUnavailablePage } from "@/features/management/PlatformUnavailablePage";

export const instant = false;

export default function PlatformCompliancePage() {
  return (
    <PlatformUnavailablePage
      columns={[
        "School tenant",
        "CAC / TIN",
        "Identity verification",
        "Settlement bank",
        "Status",
        "Action",
      ]}
      dependencies={[
        "The backend does not currently have school compliance filing records, review statuses, or audit endpoints.",
        "Secure document storage, restricted access, retention rules, and an approved verification workflow are required before collecting identity or bank documents.",
        "CAC, TIN, BVN/NIN, and bank verification must use an approved compliance process; no KYC decision will enable live collections from this screen.",
      ]}
      dependencyTitle="Compliance and KYC review is not configured"
      description="Review school compliance filings when secure KYC records and an approved verification workflow are available."
      emptyDescription="No KYC endpoint or filing records are available. Identity, bank, and document details are not invented or collected by this page."
      emptyTitle="Compliance filing records are unavailable"
      exportLabel="Export Audit Log"
      filters={["All", "Pending", "On Hold", "Verified"]}
      metrics={[
        {
          label: "Pending KYC reviews",
          detail: "No compliance review queue is available.",
        },
        {
          label: "Verified schools",
          detail: "School account status is not a KYC verification result.",
        },
        {
          label: "Compliance holds",
          detail: "No compliance hold records are available.",
        },
        {
          label: "Average review SLA",
          detail: "No review history is available to calculate an SLA.",
        },
      ]}
      searchPlaceholder="Search school name or registration number…"
      tableDescription="CAC incorporation, identity and settlement-bank verification."
      tableTitle="Tenant compliance filings"
      title="School Compliance & KYC"
    />
  );
}
