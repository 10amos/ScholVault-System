import { ResourcePage } from "@/features/management/ResourcePage";

export default function AdminTransactionsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice", label: "Invoice ID" },
        { key: "reference", label: "Reference" },
        { key: "payment_method", label: "Method" },
        { key: "amount", label: "Amount" },
        { key: "paid_at", label: "Paid at" },
        { key: "recorded_by", label: "Recorded by" },
      ]}
      description="Manual payment entries are immutable and restricted to financial staff."
      endpoint="/payments/allocations/"
      title="Payment records"
    />
  );
}
