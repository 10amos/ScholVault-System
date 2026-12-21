import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const links = [
  { href: "/accountant/dashboard", label: "Dashboard" },
  { href: "/accountant/fees", label: "Fees" },
  { href: "/accountant/transactions", label: "Transactions" },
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
