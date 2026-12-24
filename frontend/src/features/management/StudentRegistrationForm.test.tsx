import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { StudentRegistrationForm } from "@/features/management/StudentRegistrationForm";

const mockApiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {},
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

vi.mock("@/features/authentication/hooks/useAuth", () => ({
  useAuth: () => ({ user: { active_school: { id: "school-1" } } }),
}));

describe("StudentRegistrationForm", () => {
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
          ]);
        }
        if (endpoint === "/academics/classes/") {
          return Promise.resolve([
            { id: "class-1", name: "Year 1", level: 1, is_active: true },
            {
              id: "class-archived",
              name: "Archived",
              level: 2,
              is_active: false,
            },
          ]);
        }
        if (endpoint === "/parents/") {
          return Promise.resolve([
            {
              id: "parent-1",
              first_name: "Amina",
              last_name: "Example",
              email: "amina@example.test",
              email_verified: true,
            },
            {
              id: "parent-unverified",
              first_name: "Unverified",
              last_name: "Parent",
              email: "unverified@example.test",
              email_verified: false,
            },
          ]);
        }
        if (endpoint === "/students/" && options?.method === "POST") {
          return Promise.resolve({ admission_number: "SCH-000001" });
        }
        return Promise.reject(new Error(`Unexpected API request: ${endpoint}`));
      },
    );
  });

  afterEach(() => {
    cleanup();
  });

  it("registers a student with selected enrollment and parent relation IDs", async () => {
    render(<StudentRegistrationForm />);

    fireEvent.change(await screen.findByLabelText("First name *"), {
      target: { value: "Musa" },
    });
    fireEvent.change(screen.getByLabelText("Middle name"), {
      target: { value: "Ali" },
    });
    fireEvent.change(screen.getByLabelText("Last name *"), {
      target: { value: "Example" },
    });
    fireEvent.change(screen.getByLabelText("Date of birth *"), {
      target: { value: "2018-03-01" },
    });
    fireEvent.change(screen.getByLabelText("Gender *"), {
      target: { value: "MALE" },
    });
    fireEvent.change(screen.getByLabelText("Academic session"), {
      target: { value: "session-1" },
    });
    fireEvent.change(screen.getByLabelText("Class"), {
      target: { value: "class-1" },
    });
    fireEvent.change(screen.getByLabelText(/Enrollment date/), {
      target: { value: "2026-09-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add parent" }));
    fireEvent.change(screen.getByLabelText("Parent account"), {
      target: { value: "parent-1" },
    });

    expect(
      screen.queryByRole("option", { name: /Archived/ }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("option", { name: /Unverified Parent/ }),
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Register student" }));

    expect(
      await screen.findByText(
        "Student registered. Admission number: SCH-000001",
      ),
    ).toBeInTheDocument();
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        "/students/",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({
            first_name: "Musa",
            middle_name: "Ali",
            last_name: "Example",
            date_of_birth: "2018-03-01",
            gender: "MALE",
            academic_session_id: "session-1",
            class_id: "class-1",
            enrollment_date: "2026-09-01",
            parent_links: [
              {
                parent_id: "parent-1",
                relationship_type: "GUARDIAN",
                is_primary_contact: true,
                can_receive_notifications: true,
              },
            ],
          }),
        }),
      );
    });
  });

  it("requires session and class to be selected together", async () => {
    render(<StudentRegistrationForm />);
    fireEvent.change(await screen.findByLabelText("First name *"), {
      target: { value: "Musa" },
    });
    fireEvent.change(screen.getByLabelText("Last name *"), {
      target: { value: "Example" },
    });
    fireEvent.change(screen.getByLabelText("Date of birth *"), {
      target: { value: "2018-03-01" },
    });
    fireEvent.change(screen.getByLabelText("Gender *"), {
      target: { value: "MALE" },
    });
    fireEvent.change(await screen.findByLabelText("Academic session"), {
      target: { value: "session-1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Register student" }));

    expect(
      await screen.findByText(
        "Choose both an academic session and class to enroll the student.",
      ),
    ).toBeInTheDocument();
    expect(mockApiRequest).not.toHaveBeenCalledWith(
      "/students/",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
