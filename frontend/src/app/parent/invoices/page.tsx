import { ResourcePage } from "@/features/management/ResourcePage";

export default function ParentInvoicesPage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice_number", label: "Invoice" },
        { key: "student", label: "Student ID" },
        { key: "academic_session", label: "Session" },
        { key: "term", label: "Term" },
        { key: "total_amount", label: "Total" },
        { key: "amount_paid", label: "Paid" },
        { key: "balance_due", label: "Balance" },
        { key: "status", label: "Status" },
        { key: "due_date", label: "Due date" },
      ]}
      description="Invoices and balances for students linked to your verified parent account."
      detailPrefix="/parent/invoices/"
      endpoint="/invoices/"
      title="Invoices"
    />
  );
}
