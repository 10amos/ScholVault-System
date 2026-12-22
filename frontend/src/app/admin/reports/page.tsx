import { ResourcePage } from "@/features/management/ResourcePage";

export default function AdminReportsPage() {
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
      description="School-scoped invoice ledger and outstanding balances."
      endpoint="/invoices/"
      title="Financial reports"
    />
  );
}
