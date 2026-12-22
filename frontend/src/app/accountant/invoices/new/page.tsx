import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantNewInvoicePage() {
  return (
    <ResourcePage
      columns={[]}
      description="Create a draft invoice from approved fee structures."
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
      ]}
      title="Create invoice draft"
    />
  );
}
