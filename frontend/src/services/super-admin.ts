import { apiRequest } from "@/services/api";

export type PlatformProviderState =
  | "NOT_SELECTED"
  | "NOT_CONFIGURED"
  | "LIVE_KEY_BLOCKED"
  | "SANDBOX_CONFIGURED"
  | "KEY_FORMAT_REVIEW"
  | "UNAVAILABLE";

export type PlatformWebhookStatus = "RECEIVED" | "PROCESSED" | "REJECTED";

export type PlatformPaymentProvider = {
  key: string;
  name: string;
  implemented: boolean;
  environment: string;
  state: PlatformProviderState;
  live_processing_enabled: boolean;
  capability: string;
};

export type PlatformWebhookEvent = {
  event_key: string;
  provider: string;
  event_type: string;
  reference: string;
  school_name: string | null;
  signature_valid: boolean;
  status: PlatformWebhookStatus;
  received_at: string;
  processed_at: string | null;
  processing_time_ms: number | null;
};

export type PlatformPaymentOverview = {
  summary: {
    supported_rails: number;
    configured_rails: number;
    verified_deposits_24h_count: number;
    verified_deposits_24h_amount: string;
    webhook_events_24h_count: number;
    processed_webhooks_24h_count: number;
    rejected_webhooks_24h_count: number;
    webhook_processing_rate_24h: number | null;
    provider_api_latency_ms: number | null;
  };
  providers: PlatformPaymentProvider[];
  events: PlatformWebhookEvent[];
  pagination: {
    count: number;
    next: string | null;
    previous: string | null;
  };
};

export function getPlatformPaymentOverview({
  limit = 25,
  offset = 0,
  search = "",
  status = "",
}: {
  limit?: number;
  offset?: number;
  search?: string;
  status?: PlatformWebhookStatus | "";
} = {}) {
  const query = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  if (search.trim()) {
    query.set("search", search.trim());
  }
  if (status) {
    query.set("status", status);
  }
  return apiRequest<PlatformPaymentOverview>(
    `/payments/platform-overview/?${query.toString()}`,
  );
}
