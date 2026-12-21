export type SchoolMembership = {
  id: string;
  school: string;
  school_name: string;
  role:
    | "SUPER_ADMIN"
    | "SCHOOL_ADMIN"
    | "SCHOOL_ACCOUNTANT"
    | "TEACHER"
    | "PARENT";
  is_active: boolean;
};

export type AuthUser = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone_number: string;
  email_verified: boolean;
  is_active: boolean;
  is_superuser: boolean;
  memberships: SchoolMembership[];
  active_school: { id: string; name: string } | null;
  roles: SchoolMembership["role"][];
  permissions: string[];
};

export type SessionResponse = {
  user: Omit<
    AuthUser,
    "memberships" | "active_school" | "roles" | "permissions"
  >;
  memberships: SchoolMembership[];
  active_school: { id: string } | null;
};
