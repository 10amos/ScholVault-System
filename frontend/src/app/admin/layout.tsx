import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const allowedRoles = ["SCHOOL_ADMIN", "SUPER_ADMIN"] as const;

const links = [
  { href: "/admin/dashboard", label: "Dashboard" },
  { href: "/admin/students", label: "Students" },
  { href: "/admin/parents", label: "Parents" },
  { href: "/admin/academics/sessions", label: "Academic sessions" },
  { href: "/admin/academics/terms", label: "Terms" },
  { href: "/admin/academics/classes", label: "Classes" },
  { href: "/admin/fees", label: "Fee categories" },
  { href: "/admin/fees/structures", label: "Fee structures" },
  { href: "/admin/invoices", label: "Invoices" },
  { href: "/admin/collections", label: "Collections" },
  { href: "/admin/staff/invite", label: "Invite staff" },
  { href: "/admin/settings", label: "School settings" },
  { href: "/admin/transactions", label: "Transactions" },
  { href: "/admin/reports", label: "Reports" },
  { href: "/admin/finance", label: "Finance overview" },
];

export default function AdminLayout({ children }: { children: ReactNode }) {
  return (
    <ProtectedPortal allowedRoles={[...allowedRoles]}>
      <PortalLayout links={links} portalName="School administration">
        {children}
      </PortalLayout>
    </ProtectedPortal>
  );
}
