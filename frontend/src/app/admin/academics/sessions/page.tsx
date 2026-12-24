import { ResourcePage } from "@/features/management/ResourcePage";

export const instant = false;

export default function AcademicSessionsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "name", label: "Session" },
        { key: "start_date", label: "Starts" },
        { key: "end_date", label: "Ends" },
        { key: "status", label: "Status" },
        { key: "is_current", label: "Current" },
      ]}
      description="Create school-year periods and review current session status."
      endpoint="/academics/sessions/"
      fields={[
        { key: "name", label: "Session name", required: true },
        { key: "start_date", label: "Start date", type: "date", required: true },
        { key: "end_date", label: "End date", type: "date", required: true },
      ]}
      title="Academic sessions"
    />
  );
}
