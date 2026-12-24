import { describe, expect, it } from "vitest";

import { portalPathForUser } from "@/features/authentication/components/ProtectedPortal";
import type { SchoolMembership } from "@/features/authentication/types/auth";

describe("portalPathForUser", () => {
  it("routes platform super-admins to the platform dashboard", () => {
    expect(portalPathForUser({ is_superuser: true, memberships: [] })).toBe(
      "/super-admin/dashboard",
    );
  });

  it("keeps school administrators on the school dashboard", () => {
    const membership: SchoolMembership = {
      id: "membership-1",
      school: "school-1",
      school_name: "North School",
      role: "SCHOOL_ADMIN",
      is_active: true,
    };

    expect(
      portalPathForUser({
        is_superuser: false,
        memberships: [membership],
      }),
    ).toBe("/admin/dashboard");
  });
});
