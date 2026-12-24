import Link from "next/link";

import { ResourcePage } from "@/features/management/ResourcePage";

export const instant = false;

export default function AdminStudentsPage() {
  return (
    <div className="space-y-5">
      <div className="flex justify-end">
        <Link
          className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white"
          href="/admin/students/new"
        >
          Register student
        </Link>
      </div>
      <ResourcePage
        columns={[
          { key: "admission_number", label: "Admission no." },
          { key: "first_name", label: "First name" },
          { key: "last_name", label: "Last name" },
          { key: "gender", label: "Gender" },
          { key: "status", label: "Status" },
        ]}
        description="Search and review students belonging to your active school."
        detailPrefix="/admin/students/"
        endpoint="/students/"
        title="Students"
      />
    </div>
  );
}
