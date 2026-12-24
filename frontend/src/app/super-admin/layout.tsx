import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const links = [
  { href: "/super-admin/dashboard", label: "Platform overview" },
  { href: "/super-admin/schools/new", label: "Onboard a school" },
  { href: "/super-admin/payment-gateways", label: "Payment Gateways" },
  { href: "/super-admin/settlement-batches", label: "Settlement Batches" },
  { href: "/super-admin/compliance", label: "Compliance & KYC" },
];

export default function SuperAdminLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <ProtectedPortal allowedRoles={[]} requirePlatformAdmin>
      <PortalLayout links={links} portalName="Platform administration">
        {children}
      </PortalLayout>
    </ProtectedPortal>
  );
}
