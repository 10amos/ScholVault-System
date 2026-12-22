import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PlatformDashboard } from "@/features/management/PlatformDashboard";

const mockGetPlatformOverview = vi.fn();

vi.mock("@/services/platform", () => ({
  getPlatformOverview: (...args: unknown[]) => mockGetPlatformOverview(...args),
}));

vi.mock("@/features/authentication/hooks/useAuth", () => ({
  useAuth: () => ({ user: { first_name: "Ayo" } }),
}));

describe("PlatformDashboard", () => {
  afterEach(() => {
    cleanup();
    mockGetPlatformOverview.mockReset();
  });

  it("shows platform-wide school counts and only available tenant data", async () => {
    mockGetPlatformOverview.mockResolvedValue({
      summary: {
        total_schools: 3,
        active_schools: 1,
        inactive_schools: 1,
        suspended_schools: 1,
      },
      schools: [
        {
          id: "school-1",
          name: "North School",
          school_code: "NORTH",
          city: "Lagos",
          state: "Lagos",
          country: "Nigeria",
          status: "ACTIVE",
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      pagination: { count: 3, next: null, previous: null },
    });

    render(<PlatformDashboard />);

    expect(await screen.findByText("Welcome back, Ayo")).toBeInTheDocument();
    expect(screen.getByText("School tenants")).toBeInTheDocument();
    expect(screen.getByText("North School")).toBeInTheDocument();
    expect(
      screen.getByText("Provider uptime is not exposed by the current API."),
    ).toBeInTheDocument();
    expect(screen.getByText("Pending KYC reviews")).toBeInTheDocument();
    expect(screen.getByText("Today's payout batch")).toBeInTheDocument();
    expect(screen.queryByText("₦1.42B")).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Suspended (1)" }),
    ).toBeInTheDocument();
  });

  it("uses the backend school-status filter when a status is selected", async () => {
    mockGetPlatformOverview.mockResolvedValue({
      summary: {
        total_schools: 3,
        active_schools: 1,
        inactive_schools: 1,
        suspended_schools: 1,
      },
      schools: [],
      pagination: { count: 1, next: null, previous: null },
    });

    render(<PlatformDashboard />);
    await screen.findByText("Welcome back, Ayo");
    fireEvent.click(screen.getByRole("button", { name: "Active (1)" }));

    await waitFor(() => {
      expect(mockGetPlatformOverview).toHaveBeenLastCalledWith({
        limit: 5,
        offset: 0,
        search: "",
        status: "ACTIVE",
      });
    });
  });
});
