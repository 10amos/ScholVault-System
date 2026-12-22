import { apiRequest } from "@/services/api";

export type StaffRole = "SCHOOL_ADMIN" | "SCHOOL_ACCOUNTANT" | "TEACHER";

export type StaffInvitation = {
  id: string;
  email: string;
  role: StaffRole;
  expires_at: string;
  status: "PENDING" | "ACCEPTED" | "CANCELED" | "EXPIRED";
};

export function createStaffInvitation(email: string, role: StaffRole) {
  return apiRequest<StaffInvitation>("/auth/invitations/staff/", {
    method: "POST",
    body: JSON.stringify({ email, role }),
  });
}
