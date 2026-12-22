import { ResourcePage } from "@/features/management/ResourcePage";

export default function NewStudentPage() {
  return (
    <ResourcePage
      columns={[]}
      createEndpoint="/students/"
      description="Register a student, optionally enroll them, and link verified parent accounts."
      endpoint="/students/"
      fields={[
        { key: "first_name", label: "First name", required: true },
        { key: "middle_name", label: "Middle name" },
        { key: "last_name", label: "Last name", required: true },
        { key: "date_of_birth", label: "Date of birth", type: "date", required: true },
        {
          key: "gender",
          label: "Gender",
          placeholder: "FEMALE, MALE, OTHER, or NOT_SPECIFIED",
          required: true,
        },
        { key: "admission_number", label: "Admission number (optional)" },
        { key: "academic_session_id", label: "Academic session ID" },
        { key: "class_id", label: "Class ID" },
        { key: "enrollment_date", label: "Enrollment date", type: "date" },
        {
          key: "parent_links",
          label: "Parent links (JSON array)",
          type: "textarea",
          placeholder:
            '[{"parent_id":"uuid","relationship_type":"GUARDIAN","is_primary_contact":true}]',
        },
      ]}
      title="Register student"
    />
  );
}
