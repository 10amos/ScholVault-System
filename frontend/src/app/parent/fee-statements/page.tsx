import { ResourcePage } from "@/features/management/ResourcePage";

export default function ParentFeeStatementsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice_number", label: "Invoice" },
        { key: "student", label: "Student ID" },
        { key: "academic_session", label: "Session" },
        { key: "term", label: "Term" },
        { key: "total_amount", label: "Total" },
        { key: "amount_paid", label: "Paid" },
        { key: "balance_due", label: "Outstanding" },
      ]}
      description="Fee statements for students linked to your verified account."
      endpoint="/invoices/"
      title="Fee statements"
    />
  );
}
