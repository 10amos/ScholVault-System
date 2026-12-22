import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PlatformComplianceQueue } from "@/features/management/PlatformComplianceQueue";
import { PlatformPaymentGateways } from "@/features/management/PlatformPaymentGateways";
import { PlatformSettlementBatches } from "@/features/management/PlatformSettlementBatches";

const mockGetPlatformPaymentOverview = vi.fn();

vi.mock("@/services/platform-payments", () => ({
  getPlatformPaymentOverview: (...args: unknown[]) =>
    mockGetPlatformPaymentOverview(...args),
}));

describe("platform admin screens", () => {
  afterEach(() => {
    cleanup();
    mockGetPlatformPaymentOverview.mockReset();
  });

  it("shows verified gateway aggregates and sanitized webhook details", async () => {
    mockGetPlatformPaymentOverview.mockResolvedValue({
      summary: {
        supported_rails: 1,
        configured_rails: 1,
        verified_deposits_24h_count: 2,
        verified_deposits_24h_amount: "1250.00",
        webhook_events_24h_count: 2,
        processed_webhooks_24h_count: 2,
        rejected_webhooks_24h_count: 0,
        webhook_processing_rate_24h: 100,
        provider_api_latency_ms: null,
      },
      providers: [
        {
          key: "PAYSTACK",
          name: "Paystack Checkout",
          implemented: true,
          environment: "Sandbox only",
          state: "SANDBOX_CONFIGURED",
          live_processing_enabled: false,
          capability: "Parent wallet deposits",
        },
        {
          key: "PROVIDUS",
          name: "Providus Virtual Accounts",
          implemented: false,
          environment: "Not integrated",
          state: "UNAVAILABLE",
          live_processing_enabled: false,
          capability: "Virtual accounts are not implemented",
        },
        {
          key: "NIBSS",
          name: "NIBSS Instant Settlement",
          implemented: false,
          environment: "Not integrated",
          state: "UNAVAILABLE",
          live_processing_enabled: false,
          capability: "Settlement processing is not implemented",
        },
      ],
      events: [
        {
          event_key: "a".repeat(64),
          provider: "PAYSTACK",
          event_type: "charge.success",
          reference: "SV-SAFE-001",
          school_name: "North Academy",
          signature_valid: true,
          status: "PROCESSED",
          received_at: "2026-12-22T14:00:00Z",
          processed_at: "2026-12-22T14:00:00.034Z",
          processing_time_ms: 34,
        },
      ],
      pagination: { count: 1, next: null, previous: null },
    });

    render(<PlatformPaymentGateways />);

    expect(await screen.findByText("Paystack Checkout")).toBeInTheDocument();
    expect(screen.getByText("₦1,250.00")).toBeInTheDocument();
    expect(screen.getByText("100.00%")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Inspect" }));

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getAllByText("North Academy")).toHaveLength(2);
    expect(
      screen.queryByText(/raw-secret|private-payload/i),
    ).not.toBeInTheDocument();
  });

  it("applies webhook filters through the platform API", async () => {
    mockGetPlatformPaymentOverview.mockResolvedValue({
      summary: {
        supported_rails: 1,
        configured_rails: 0,
        verified_deposits_24h_count: 0,
        verified_deposits_24h_amount: "0.00",
        webhook_events_24h_count: 0,
        processed_webhooks_24h_count: 0,
        rejected_webhooks_24h_count: 0,
        webhook_processing_rate_24h: null,
        provider_api_latency_ms: null,
      },
      providers: [],
      events: [],
      pagination: { count: 0, next: null, previous: null },
    });

    render(<PlatformPaymentGateways />);
    await screen.findByText("Recent gateway webhook events");
    fireEvent.click(screen.getByRole("button", { name: "Rejected" }));

    await waitFor(() => {
      expect(mockGetPlatformPaymentOverview).toHaveBeenLastCalledWith({
        limit: 25,
        offset: 0,
        search: "",
        status: "REJECTED",
      });
    });
  });

  it("does not present settlement batches as available without backend records", () => {
    render(<PlatformSettlementBatches />);

    expect(
      screen.getByText("Payout batch tracking is not available"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Release scheduled batch" }),
    ).toBeDisabled();
    expect(
      screen.getByText(/does not create, schedule, or release payouts/),
    ).toBeInTheDocument();
  });

  it("keeps compliance records and review actions unavailable without KYC data", () => {
    render(<PlatformComplianceQueue />);

    expect(
      screen.getByText("No KYC workflow is available yet"),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Not tracked")).toHaveLength(3);
    expect(
      screen.getByRole("button", { name: "Review filing" }),
    ).toBeDisabled();
    expect(
      screen.getByText(/No compliance filing records are available/),
    ).toBeInTheDocument();
  });
});
