import Link from "next/link";

import { ResourcePage } from "@/features/management/ResourcePage";

export default function AccountantInvoicesPage() {
  return (
    <div className="space-y-5">
      <div className="flex justify-end">
        <Link
          className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white"
          href="/accountant/invoices/new"
        >
          Create invoice
        </Link>
      </div>
      <ResourcePage
        columns={[
          { key: "invoice_number", label: "Invoice" },
          { key: "student", label: "Student ID" },
          { key: "total_amount", label: "Total" },
          { key: "balance_due", label: "Balance" },
          { key: "status", label: "Status" },
          { key: "due_date", label: "Due date" },
        ]}
        description="Manage financial records permitted by your school role."
        detailPrefix="/accountant/invoices/"
        endpoint="/invoices/"
        title="Invoices"
      />
    </div>
  );
}
