import { ResourcePage } from "@/features/management/ResourcePage";

export default function TermsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "name", label: "Term" },
        { key: "academic_session", label: "Session" },
        { key: "start_date", label: "Starts" },
        { key: "end_date", label: "Ends" },
        { key: "fee_collection_date", label: "Fee date" },
        { key: "status", label: "Status" },
      ]}
      description="Configure terms within the active school's academic sessions."
      endpoint="/academics/terms/"
      fields={[
        { key: "academic_session", label: "Academic session ID", required: true },
        { key: "name", label: "Term name", required: true },
        { key: "start_date", label: "Start date", type: "date", required: true },
        { key: "end_date", label: "End date", type: "date", required: true },
        { key: "fee_collection_date", label: "Fee collection date", type: "date" },
      ]}
      title="Terms"
    />
  );
}
