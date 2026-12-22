import { apiRequest } from "@/services/api";

export type PlatformSchool = {
  id: string;
  name: string;
  school_code: string;
  city: string;
  state: string;
  country: string;
  status: "ACTIVE" | "INACTIVE" | "SUSPENDED";
  created_at: string;
};

export type PlatformOverviewResponse = {
  summary: {
    total_schools: number;
    active_schools: number;
    inactive_schools: number;
    suspended_schools: number;
  };
  schools: PlatformSchool[];
  pagination: {
    count: number;
    next: string | null;
    previous: string | null;
  };
};

export type PlatformSchoolStatus = PlatformSchool["status"];

export type NewPlatformSchool = {
  name: string;
  school_code: string;
  email: string;
  phone_number: string;
  address: string;
  city: string;
  state: string;
  country: string;
};

export function createPlatformSchool(school: NewPlatformSchool) {
  return apiRequest<PlatformSchool>("/schools/", {
    method: "POST",
    body: JSON.stringify(school),
  });
}

export function getPlatformOverview({
  limit,
  offset,
  search = "",
  status = "",
}: {
  limit: number;
  offset: number;
  search?: string;
  status?: PlatformSchoolStatus | "";
}) {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  if (search.trim()) query.set("search", search.trim());
  if (status) query.set("status", status);
  return apiRequest<PlatformOverviewResponse>(
    `/schools/platform-overview/?${query.toString()}`,
  );
}
