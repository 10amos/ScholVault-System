import { ResourcePage } from "@/features/management/ResourcePage";

export default function AdminFeesPage() {
  return (
    <ResourcePage
      columns={[
        { key: "name", label: "Category" },
        { key: "description", label: "Description" },
        { key: "is_active", label: "Active" },
      ]}
      description="Configure fee categories for the active school."
      endpoint="/fees/categories/"
      fields={[
        { key: "name", label: "Category name", required: true },
        { key: "description", label: "Description" },
      ]}
      title="Fee categories"
    />
  );
}
