import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ParentInvitationManager } from "@/features/management/ParentInvitationManager";

const mockApiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {},
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

vi.mock("@/features/authentication/hooks/useAuth", () => ({
  useAuth: () => ({ user: { active_school: { id: "school-1" } } }),
}));

describe("ParentInvitationManager", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockImplementation(
      (endpoint: string, options?: { method?: string }) => {
        if (endpoint === "/students/?status=ACTIVE") {
          return Promise.resolve([
            {
              id: "student-1",
              first_name: "Musa",
              middle_name: "Ali",
              last_name: "Example",
              admission_number: "NORTH-000001",
            },
          ]);
        }
        if (endpoint.startsWith("/parents/?")) {
          return Promise.resolve([]);
        }
        if (
          endpoint === "/parents/invitations/" &&
          options?.method === "POST"
        ) {
          return Promise.resolve({
            email: "amina@example.test",
            email_delivery: "provider",
          });
        }
        if (
          endpoint === "/parents/invitations/resend/" &&
          options?.method === "POST"
        ) {
          return Promise.resolve({
            email: "amina@example.test",
            email_delivery: "provider",
          });
        }
        return Promise.reject(new Error(`Unexpected API request: ${endpoint}`));
      },
    );
  });

  afterEach(() => {
    cleanup();
  });

  it("sends an invitation with the selected student UUID and relationship", async () => {
    render(<ParentInvitationManager />);

    fireEvent.change(await screen.findByLabelText("Parent email *"), {
      target: { value: "amina@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Student *"), {
      target: { value: "student-1" },
    });
    fireEvent.change(screen.getByLabelText("Relationship *"), {
      target: { value: "MOTHER" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Invitation email submitted to the configured provider for amina@example.test",
    );
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        "/parents/invitations/",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            email: "amina@example.test",
            student_id: "student-1",
            relationship_type: "MOTHER",
          }),
        }),
      );
    });
  });

  it("does not enable invitations when there are no active students", async () => {
    mockApiRequest.mockImplementation((endpoint: string) =>
      Promise.resolve(endpoint.startsWith("/parents/?") ? [] : []),
    );
    render(<ParentInvitationManager />);

    expect(
      await screen.findByText(
        "Register an active student before inviting a parent or guardian.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Send invitation" }),
    ).toBeDisabled();
  });

  it("resends a pending invitation using the entered parent email", async () => {
    render(<ParentInvitationManager />);
    fireEvent.change(await screen.findByLabelText("Parent email *"), {
      target: { value: "amina@example.test" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: "Resend pending invitation" }),
    );

    expect(
      await screen.findByRole("status"),
    ).toHaveTextContent(
      "A new invitation was sent to amina@example.test. The previous invitation link is no longer valid.",
    );
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/parents/invitations/resend/",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ email: "amina@example.test" }),
      }),
    );
  });
});
