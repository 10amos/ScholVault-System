import { ResourcePage } from "@/features/management/ResourcePage";

export const instant = false;

export default function ParentChildrenPage() {
  return (
    <ResourcePage
      columns={[
        { key: "admission_number", label: "Admission number" },
        { key: "first_name", label: "First name" },
        { key: "last_name", label: "Last name" },
        { key: "gender", label: "Gender" },
        { key: "status", label: "Status" },
      ]}
      description="Only students connected to your verified parent relationships are shown."
      detailPrefix="/parent/children/"
      endpoint="/students/"
      title="My children"
    />
  );
}
