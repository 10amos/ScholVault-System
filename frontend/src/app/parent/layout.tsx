import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const links = [
  { href: "/parent/dashboard", label: "Dashboard" },
  { href: "/parent/wallet", label: "Wallet" },
  { href: "/parent/invoices", label: "Invoices" },
];

export default function ParentLayout({ children }: { children: ReactNode }) {
  return (
    <ProtectedPortal allowedRoles={["PARENT"]}>
      <PortalLayout links={links} portalName="Parent portal">
        {children}
      </PortalLayout>
    </ProtectedPortal>
  );
}
