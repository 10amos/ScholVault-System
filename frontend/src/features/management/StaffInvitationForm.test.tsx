import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { StaffInvitationForm } from "@/features/management/StaffInvitationForm";
import { createStaffInvitation } from "@/features/authentication/services/invitations";

vi.mock("@/features/authentication/services/invitations", () => ({
  createStaffInvitation: vi.fn(),
}));

describe("StaffInvitationForm", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("creates an invitation using the selected backend role and confirms the response", async () => {
    vi.mocked(createStaffInvitation).mockResolvedValue({
      id: "inv-1",
      email: "accountant@example.test",
      role: "SCHOOL_ACCOUNTANT",
      expires_at: "2027-01-05T00:00:00Z",
      status: "PENDING",
    });
    render(<StaffInvitationForm />);

    fireEvent.change(screen.getByLabelText("Staff email"), {
      target: { value: "accountant@example.test" },
    });
    fireEvent.change(screen.getByLabelText("School role"), {
      target: { value: "SCHOOL_ACCOUNTANT" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));

    await waitFor(() => {
      expect(createStaffInvitation).toHaveBeenCalledWith(
        "accountant@example.test",
        "SCHOOL_ACCOUNTANT",
      );
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Invitation created for accountant@example.test as School accountant.",
    );
  });

  it("shows a backend error instead of a success state", async () => {
    vi.mocked(createStaffInvitation).mockRejectedValue(
      new Error("A pending invitation already exists."),
    );
    render(<StaffInvitationForm />);
    fireEvent.change(screen.getByLabelText("Staff email"), {
      target: { value: "teacher@example.test" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "A pending invitation already exists.",
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
