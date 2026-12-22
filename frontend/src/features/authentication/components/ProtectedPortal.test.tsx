import { describe, expect, it } from "vitest";

import { portalPathForUser } from "@/features/authentication/components/ProtectedPortal";
import type { SchoolMembership } from "@/features/authentication/types/auth";

const schoolMembership: SchoolMembership = {
  id: "membership-id",
  school: "school-id",
  school_name: "Example School",
  role: "SCHOOL_ADMIN",
  is_active: true,
};

describe("portalPathForUser", () => {
  it("sends platform superusers to the separate platform dashboard", () => {
    expect(portalPathForUser({ is_superuser: true, memberships: [] })).toBe(
      "/super-admin/dashboard",
    );
  });

  it("keeps school administrators in their school dashboard", () => {
    expect(
      portalPathForUser({
        is_superuser: false,
        memberships: [schoolMembership],
      }),
    ).toBe("/admin/dashboard");
  });
});
