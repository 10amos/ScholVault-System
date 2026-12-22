import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantBulkInvoicePage() {
  return (
    <ResourcePage
      columns={[]}
      createEndpoint="/invoices/bulk-generate/"
      description="Generate invoices atomically for a class, selected students, or the full school population."
      endpoint="/invoices/"
      fields={[
        { key: "academic_session_id", label: "Academic session ID", required: true },
        { key: "term_id", label: "Term ID", required: true },
        { key: "class_id", label: "Class ID (optional)" },
        { key: "student_ids", label: "Student UUIDs (JSON array)" },
        { key: "all_students", label: "All students (true or false)" },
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
