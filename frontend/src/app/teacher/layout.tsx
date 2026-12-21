import type { ReactNode } from "react";

import { PortalLayout } from "@/components/PortalLayout";
import { ProtectedPortal } from "@/features/authentication/components/ProtectedPortal";

const links = [
  { href: "/teacher/dashboard", label: "Dashboard" },
  { href: "/teacher/classes", label: "My classes" },
];

export default function TeacherLayout({ children }: { children: ReactNode }) {
  return (
    <ProtectedPortal allowedRoles={["TEACHER"]}>
      <PortalLayout links={links} portalName="Teacher workspace">
        {children}
      </PortalLayout>
    </ProtectedPortal>
  );
}
