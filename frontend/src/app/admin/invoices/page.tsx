import Link from "next/link";

import { ResourcePage } from "@/features/management/ResourcePage";

export default function AdminInvoicesPage() {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap justify-end gap-3">
        <Link
          className="rounded-md border border-blue-700 px-4 py-2 text-sm font-semibold text-blue-800"
          href="/admin/invoices/bulk"
        >
          Bulk generate
        </Link>
        <Link
          className="rounded-md bg-blue-700 px-4 py-2 text-sm font-semibold text-white"
          href="/admin/invoices/new"
        >
          Create invoice
        </Link>
      </div>
      <ResourcePage
        columns={[
          { key: "invoice_number", label: "Invoice" },
          { key: "student", label: "Student ID" },
          { key: "parent", label: "Parent ID" },
          { key: "term", label: "Term" },
          { key: "total_amount", label: "Total" },
          { key: "balance_due", label: "Balance" },
          { key: "status", label: "Status" },
          { key: "due_date", label: "Due date" },
        ]}
        description="Review invoices, balances, due dates, and status for your school."
        detailPrefix="/admin/invoices/"
        endpoint="/invoices/"
        title="Invoices"
      />
    </div>
  );
}
