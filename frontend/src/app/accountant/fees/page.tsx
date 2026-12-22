import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantFeesPage() {
  return (
    <ResourcePage
      columns={[
        { key: "academic_session", label: "Session" },
        { key: "term", label: "Term" },
        { key: "class_level", label: "Class" },
        { key: "fee_category", label: "Category" },
        { key: "amount", label: "Amount" },
        { key: "is_active", label: "Active" },
      ]}
      description="Review fee structures for your assigned school."
      endpoint="/fees/structures/"
      title="Fee structures"
    />
  );
}
