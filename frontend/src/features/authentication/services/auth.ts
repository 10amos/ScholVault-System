import { apiRequest } from "@/services/api";
import type {
  AuthUser,
  SessionResponse,
} from "@/features/authentication/types/auth";

export type SchoolOption = {
  id: string;
  name: string;
  school_code?: string;
  status?: "ACTIVE" | "INACTIVE" | "SUSPENDED";
  city?: string;
  state?: string;
  country?: string;
};

export async function login(email: string, password: string) {
  return apiRequest<SessionResponse>("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getCurrentUser() {
  return apiRequest<AuthUser>("/auth/me/");
}

export function logout() {
  return apiRequest<void>("/auth/logout/", { method: "POST" });
}

export function registerParent(input: {
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string;
  password: string;
  password_confirm: string;
  reference: string;
}) {
  return apiRequest<{ message: string }>("/auth/register/parent/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function requestPasswordReset(email: string) {
  return apiRequest<{ message: string }>("/auth/password/reset/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export function confirmPasswordReset(input: {
  uid: string;
  token: string;
  new_password: string;
  password_confirm: string;
}) {
  return apiRequest<{ message: string }>("/auth/password/reset/confirm/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function verifyEmail(token: string) {
  return apiRequest<{ message: string }>("/auth/verify-email/", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export function resendVerification(email: string) {
  return apiRequest<{ message: string }>("/auth/resend-verification/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export function acceptInvitation(input: {
  token: string;
  first_name?: string;
  last_name?: string;
  phone_number?: string;
  password?: string;
  password_confirm?: string;
}) {
  return apiRequest<SessionResponse>("/auth/invitations/accept/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function selectActiveSchool(schoolId: string) {
  return apiRequest<{ active_school: { id: string; name: string } }>(
    "/auth/me/active-school/",
    {
      method: "POST",
      body: JSON.stringify({ school_id: schoolId }),
    },
  );
}

export function getAvailableSchools() {
  return apiRequest<SchoolOption[]>("/schools/");
}
