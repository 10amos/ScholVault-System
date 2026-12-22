import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantReportsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice_number", label: "Invoice" },
        { key: "status", label: "Status" },
        { key: "total_amount", label: "Total" },
        { key: "amount_paid", label: "Paid" },
        { key: "balance_due", label: "Balance" },
        { key: "due_date", label: "Due date" },
      ]}
      description="A school-scoped invoice ledger for finance review."
      endpoint="/invoices/?status=ISSUED"
      title="Financial report"
    />
  );
}
