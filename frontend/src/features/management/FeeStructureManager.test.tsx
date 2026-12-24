import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FeeStructureManager } from "@/features/management/FeeStructureManager";

const mockApiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {},
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

vi.mock("@/features/authentication/hooks/useAuth", () => ({
  useAuth: () => ({ user: { active_school: { id: "school-1" } } }),
}));

describe("FeeStructureManager", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockImplementation(
      (endpoint: string, options?: { method?: string }) => {
        if (endpoint === "/academics/sessions/") {
          return Promise.resolve([
            {
              id: "session-1",
              name: "2026/2027",
              start_date: "2026-09-01",
              end_date: "2027-06-30",
            },
            {
              id: "session-2",
              name: "2025/2026",
              start_date: "2025-09-01",
              end_date: "2026-06-30",
            },
          ]);
        }
        if (endpoint === "/academics/terms/") {
          return Promise.resolve([
            {
              id: "term-1",
              name: "First term",
              academic_session: "session-1",
              start_date: "2026-09-01",
              end_date: "2026-12-18",
            },
            {
              id: "term-2",
              name: "Second term",
              academic_session: "session-2",
              start_date: "2025-09-01",
              end_date: "2025-12-18",
            },
          ]);
        }
        if (endpoint === "/academics/classes/") {
          return Promise.resolve([
            {
              id: "class-1",
              name: "Year 1",
              level: 1,
              is_active: true,
            },
          ]);
        }
        if (endpoint === "/fees/categories/?active=true") {
          return Promise.resolve([{ id: "category-1", name: "Tuition" }]);
        }
        if (endpoint === "/fees/structures/" && options?.method === "POST") {
          return Promise.resolve({ id: "structure-1" });
        }
        if (endpoint.startsWith("/fees/structures/")) {
          return Promise.resolve([]);
        }
        return Promise.reject(new Error(`Unexpected API request: ${endpoint}`));
      },
    );
  });

  afterEach(() => {
    cleanup();
  });

  it("submits selected IDs and a two-decimal amount", async () => {
    render(<FeeStructureManager />);

    const session = await screen.findByLabelText("Academic session");
    const term = screen.getByLabelText("Term");
    expect(term).toBeDisabled();
    fireEvent.change(session, { target: { value: "session-1" } });
    expect(term).not.toBeDisabled();
    expect(screen.getByRole("option", { name: /First term/ })).toHaveValue(
      "term-1",
    );
    expect(
      screen.queryByRole("option", { name: /Second term/ }),
    ).not.toBeInTheDocument();
    fireEvent.change(term, { target: { value: "term-1" } });
    fireEvent.change(session, { target: { value: "session-2" } });
    expect(term).toHaveValue("");
    expect(screen.getByRole("option", { name: /Second term/ })).toHaveValue(
      "term-2",
    );
    expect(
      screen.queryByRole("option", { name: /First term/ }),
    ).not.toBeInTheDocument();
    fireEvent.change(session, { target: { value: "session-1" } });
    fireEvent.change(term, { target: { value: "term-1" } });

    fireEvent.change(screen.getByLabelText("Class"), {
      target: { value: "class-1" },
    });
    fireEvent.change(screen.getByLabelText("Fee category"), {
      target: { value: "category-1" },
    });
    const amount = screen.getByLabelText("Amount (NGN)");
    expect(amount).toHaveAttribute("step", "0.01");
    expect(amount).toHaveAttribute("min", "0");
    fireEvent.change(amount, { target: { value: "12500.75" } });
    fireEvent.change(screen.getByLabelText("Effective from"), {
      target: { value: "2026-09-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await screen.findByText("Saved successfully.");
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        "/fees/structures/",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            academic_session: "session-1",
            term: "term-1",
            class_level: "class-1",
            fee_category: "category-1",
            amount: "12500.75",
            effective_from: "2026-09-01",
          }),
        }),
      );
    });
  });
});
