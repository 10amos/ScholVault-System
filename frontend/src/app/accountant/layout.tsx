import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const links = [
  { href: "/accountant/dashboard", label: "Dashboard" },
  { href: "/accountant/fees", label: "Fees" },
  { href: "/accountant/invoices", label: "Invoices" },
  { href: "/accountant/collections", label: "Collections" },
  { href: "/accountant/payments", label: "Payments" },
  { href: "/accountant/reports", label: "Reports" },
  { href: "/accountant/finance", label: "Finance overview" },
];

export default function AccountantLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <ProtectedPortal allowedRoles={["SCHOOL_ACCOUNTANT"]}>
      <PortalLayout links={links} portalName="School finance">
        {children}
      </PortalLayout>
    </ProtectedPortal>
  );
}
