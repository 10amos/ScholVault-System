import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { StudentProfile } from "@/features/management/StudentProfile";

const mockApiRequest = vi.hoisted(() =>
  vi.fn<(endpoint: string, options?: RequestInit) => Promise<unknown>>(),
);

vi.mock("@/services/api", () => ({
  API_BASE_URL: "http://localhost:8000/api/v1",
  ApiError: class ApiError extends Error {},
  apiRequest: <T,>(endpoint: string, options?: RequestInit) =>
    mockApiRequest(endpoint, options) as Promise<T>,
}));

const studentProfile = {
  admission_number: "SCH-000002",
  first_name: "Michael",
  middle_name: "",
  last_name: "Solomon",
  date_of_birth: "2023-06-12",
  gender: "MALE",
  profile_photo: "",
  status: "ACTIVE",
  outstanding_balance: "4000.00",
  enrollment_history: [
    {
      id: "enrollment-id",
      academic_session_name: "2026/2027",
      class_name: "Year 1",
      class_level_number: 1,
      enrollment_date: "2026-12-24",
      withdrawal_date: null,
      status: "ENROLLED",
    },
  ],
  parents: [
    {
      relationship_id: "relationship-id",
      first_name: "John",
      last_name: "Smart",
      email: "john@example.test",
      phone_number: "+2348000000000",
      relationship_type: "GUARDIAN",
      is_primary_contact: true,
    },
  ],
  invoices: [
    {
      id: "invoice-id",
      invoice_number: "INV-2026-001",
      status: "OVERDUE",
      total_amount: "5000.00",
      balance_due: "4000.00",
      due_date: "2026-12-30",
    },
  ],
};

describe("StudentProfile", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockResolvedValue(studentProfile);
  });

  afterEach(() => {
    cleanup();
  });

  it("renders student history and related records without JSON", async () => {
    render(<StudentProfile studentId="student-1" />);

    expect(
      await screen.findByRole("heading", { name: "Michael Solomon" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/SCH-000002/)).toBeInTheDocument();
    expect(screen.getByText("Year 1 · Level 1")).toBeInTheDocument();
    expect(screen.getByText("2026/2027")).toBeInTheDocument();
    expect(screen.getByText("John Smart")).toBeInTheDocument();
    expect(screen.getByText("Primary contact")).toBeInTheDocument();
    expect(screen.getByText("INV-2026-001")).toBeInTheDocument();
    expect(screen.queryByText("enrollment_history")).not.toBeInTheDocument();
    expect(screen.queryByText("enrollment-id")).not.toBeInTheDocument();
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/students/student-1/",
      undefined,
    );
  });

  it("shows empty states when no enrollments, guardians, or invoices exist", async () => {
    mockApiRequest.mockResolvedValue({
      ...studentProfile,
      enrollment_history: [],
      parents: [],
      invoices: [],
    });
    render(<StudentProfile studentId="student-2" />);

    expect(
      await screen.findByText("No enrollment history is available."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("No parents or guardians are linked to this student."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("No invoices have been issued for this student."),
    ).toBeInTheDocument();
  });
});
