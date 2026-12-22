import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantPaymentsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice", label: "Invoice ID" },
        { key: "reference", label: "Reference" },
        { key: "payment_method", label: "Method" },
        { key: "amount", label: "Amount" },
        { key: "paid_at", label: "Payment date" },
        { key: "recorded_by", label: "Recorded by" },
      ]}
      description="Record manually verified payments and review immutable payment history."
      endpoint="/payments/allocations/"
      fields={[
        { key: "invoice_id", label: "Invoice ID", required: true },
        { key: "amount", label: "Amount", type: "number", required: true },
        { key: "reference", label: "Receipt/reference" },
        {
          key: "payment_method",
          label: "Method",
          placeholder: "CASH, BANK_TRANSFER, POS, or OTHER",
          required: true,
        },
        { key: "notes", label: "Notes" },
      ]}
      title="Payments"
    />
  );
}
