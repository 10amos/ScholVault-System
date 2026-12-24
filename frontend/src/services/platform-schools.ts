import { apiRequest } from "@/services/api";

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

export type PlatformSchool = NewPlatformSchool & {
  id: string;
  status: "ACTIVE" | "INACTIVE" | "SUSPENDED";
};

export function createPlatformSchool(input: NewPlatformSchool) {
  return apiRequest<PlatformSchool>("/schools/onboard/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}
