import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const allowedRoles = ["SCHOOL_ADMIN", "SUPER_ADMIN"] as const;

const links = [
  { href: "/admin/dashboard", label: "Dashboard" },
  { href: "/admin/students", label: "Students" },
  { href: "/admin/parents", label: "Parents" },
  { href: "/admin/fees", label: "Fees" },
  { href: "/admin/transactions", label: "Transactions" },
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
