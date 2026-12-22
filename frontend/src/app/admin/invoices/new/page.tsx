import { ResourcePage } from "@/features/management/ResourcePage";

export default function NewInvoicePage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice_number", label: "Invoice" },
        { key: "student", label: "Student ID" },
        { key: "total_amount", label: "Total" },
        { key: "status", label: "Status" },
      ]}
      description="Create a draft invoice from fee structures belonging to the student's current school and academic period."
      endpoint="/invoices/"
      fields={[
        { key: "student_id", label: "Student ID", required: true },
        { key: "parent_id", label: "Parent ID (optional)" },
        { key: "academic_session_id", label: "Academic session ID", required: true },
        { key: "term_id", label: "Term ID", required: true },
        {
          key: "items",
          label: "Invoice items (JSON array)",
          type: "textarea",
          placeholder: '[{"fee_structure_id":"uuid","quantity":1}]',
          required: true,
        },
        { key: "discount", label: "Discount", type: "number" },
        { key: "issue_date", label: "Issue date", type: "date" },
        { key: "due_date", label: "Due date", type: "date" },
      ]}
      title="Create invoice draft"
    />
  );
}
