import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantTransactionsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice", label: "Invoice ID" },
        { key: "reference", label: "Reference" },
        { key: "payment_method", label: "Method" },
        { key: "amount", label: "Amount" },
        { key: "paid_at", label: "Paid at" },
      ]}
      description="View payment history recorded for your assigned school."
      endpoint="/payments/allocations/"
      title="Payment records"
    />
  );
}
