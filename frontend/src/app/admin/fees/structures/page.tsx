import { ResourcePage } from "@/features/management/ResourcePage";

export default function FeeStructuresPage() {
  return (
    <ResourcePage
      columns={[
        { key: "academic_session", label: "Session" },
        { key: "term", label: "Term" },
        { key: "class_level", label: "Class" },
        { key: "fee_category", label: "Category" },
        { key: "amount", label: "Amount" },
        { key: "is_mandatory", label: "Mandatory" },
        { key: "effective_from", label: "Effective from" },
        { key: "effective_until", label: "Effective until" },
      ]}
      description="Fee revisions preserve previous effective periods and issued invoice snapshots."
      endpoint="/fees/structures/"
      fields={[
        { key: "academic_session", label: "Session ID", required: true },
        { key: "term", label: "Term ID", required: true },
        { key: "class_level", label: "Class ID", required: true },
        { key: "fee_category", label: "Category ID", required: true },
        { key: "amount", label: "Amount", type: "number", required: true },
        {
          key: "effective_from",
          label: "Effective from",
          type: "date",
          required: true,
        },
      ]}
      title="Fee structures"
    />
  );
}
