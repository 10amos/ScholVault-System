import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AcademicTermsManager } from "@/features/management/AcademicTermsManager";

const mockApiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {},
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

vi.mock("@/features/authentication/hooks/useAuth", () => ({
  useAuth: () => ({ user: { active_school: { id: "school-1" } } }),
}));

describe("AcademicTermsManager", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("submits the selected academic session ID with the term", async () => {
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
          ]);
        }
        if (
          endpoint.startsWith("/academics/terms/") &&
          options?.method !== "POST"
        ) {
          return Promise.resolve([]);
        }
        if (endpoint === "/academics/terms/" && options?.method === "POST") {
          return Promise.resolve({ id: "term-1" });
        }
        return Promise.reject(new Error(`Unexpected API request: ${endpoint}`));
      },
    );

    render(<AcademicTermsManager />);
    fireEvent.change(await screen.findByLabelText("Academic session"), {
      target: { value: "session-1" },
    });
    fireEvent.change(screen.getByLabelText("Term name"), {
      target: { value: "First term" },
    });
    fireEvent.change(screen.getByLabelText("Start date"), {
      target: { value: "2026-09-01" },
    });
    fireEvent.change(screen.getByLabelText("End date"), {
      target: { value: "2026-12-18" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await screen.findByRole("status");
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        "/academics/terms/",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            academic_session: "session-1",
            name: "First term",
            start_date: "2026-09-01",
            end_date: "2026-12-18",
          }),
        }),
      );
    });
  });

  it("requires an academic session before showing the term form", async () => {
    mockApiRequest.mockImplementation((endpoint: string) =>
      Promise.resolve(endpoint === "/academics/sessions/" ? [] : []),
    );

    render(<AcademicTermsManager />);

    expect(
      await screen.findByText(
        "Create an academic session for the active school before adding a term.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Save" }),
    ).not.toBeInTheDocument();
  });
});
