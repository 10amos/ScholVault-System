import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";
import type { SchoolMembership } from "@/features/authentication/types/auth";

const platformRoles: SchoolMembership["role"][] = [];
const links = [
  { href: "/super-admin/dashboard", label: "Platform overview" },
  { href: "/super-admin/schools", label: "Schools & tenants" },
  { href: "/super-admin/payment-gateways", label: "Payment Gateways" },
  { href: "/super-admin/settlements", label: "Settlement Batches" },
  { href: "/super-admin/compliance", label: "Compliance & KYC" },
];

export default function SuperAdminLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <ProtectedPortal allowedRoles={platformRoles} requirePlatformAdmin>
      <PortalLayout
        links={links}
        portalName="Platform admin"
        workspaceName="ScholVault Global"
      >
        {children}
      </PortalLayout>
    </ProtectedPortal>
  );
}
