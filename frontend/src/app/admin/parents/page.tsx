import { ResourcePage } from "@/features/management/ResourcePage";

export default function AdminParentsPage() {
  return (
    <ResourcePage
      columns={[
        { key: "id", label: "Profile ID" },
        { key: "user", label: "Account ID" },
        { key: "occupation", label: "Occupation" },
        { key: "emergency_contact", label: "Emergency contact" },
      ]}
      createEndpoint="/parents/invitations/"
      description="Invite parents using a student in your active school. Accepted invitations create verified parent-student links."
      detailPrefix="/admin/parents/"
      endpoint="/parents/"
      fields={[
        { key: "email", label: "Parent email", type: "email", required: true },
        { key: "student_id", label: "Student ID", required: true },
        {
          key: "relationship_type",
          label: "Relationship type",
          placeholder: "GUARDIAN, FATHER, MOTHER, or OTHER",
          required: true,
        },
      ]}
      title="Parents and guardians"
    />
  );
}
