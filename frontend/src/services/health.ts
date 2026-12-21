import { apiRequest } from "@/services/api";

export type HealthStatus = {
  status: "healthy";
  service: string;
};

export function getHealthStatus() {
  return apiRequest<HealthStatus>("/health/");
}
