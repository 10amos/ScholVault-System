import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const links = [
  { href: "/parent/dashboard", label: "Dashboard" },
  { href: "/parent/children", label: "Children" },
  { href: "/parent/invoices", label: "Invoices" },
  { href: "/parent/payment-plans", label: "Payment plans" },
  { href: "/parent/wallet", label: "Wallet" },
  { href: "/parent/fee-statements", label: "Fee statements" },
  { href: "/parent/profile", label: "Profile" },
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
