import { ResourcePage } from "@/features/management/ResourcePage";

export default function ClassesPage() {
  return (
    <ResourcePage
      columns={[
        { key: "name", label: "Class" },
        { key: "level", label: "Level" },
        { key: "student_count", label: "Enrolled students" },
        { key: "is_active", label: "Active" },
      ]}
      description="Manage class groups and their current student populations."
      endpoint="/academics/classes/"
      fields={[
        { key: "name", label: "Class name", required: true },
        { key: "level", label: "Level", type: "number", required: true },
        { key: "description", label: "Description" },
      ]}
      title="Classes"
    />
  );
}
