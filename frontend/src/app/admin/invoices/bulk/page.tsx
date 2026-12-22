import { ResourcePage } from "@/features/management/ResourcePage";

export default function AdminBulkInvoicePage() {
  return (
    <ResourcePage
      columns={[
        { key: "invoice_number", label: "Invoice" },
        { key: "student", label: "Student ID" },
        { key: "total_amount", label: "Total" },
        { key: "status", label: "Status" },
      ]}
      createEndpoint="/invoices/bulk-generate/"
      description="Generate invoices in one atomic operation. Select one target scope and the applicable fee structures."
      endpoint="/invoices/"
      fields={[
        { key: "academic_session_id", label: "Academic session ID", required: true },
        { key: "term_id", label: "Term ID", required: true },
        { key: "class_id", label: "Class ID" },
        {
          key: "student_ids",
          label: "Student IDs (JSON array)",
          type: "textarea",
          placeholder: '["uuid"]',
        },
        { key: "all_students", label: "All students", type: "boolean" },
        {
          key: "fee_structure_ids",
          label: "Fee structure IDs (JSON array)",
          type: "textarea",
          placeholder: '["uuid"]',
          required: true,
        },
      ]}
      title="Bulk invoice generation"
    />
  );
}
