import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PlatformSchoolCreateForm } from "@/features/management/PlatformSchoolCreateForm";

const mockCreatePlatformSchool = vi.fn();

vi.mock("@/services/platform-schools", () => ({
  createPlatformSchool: (...args: unknown[]) =>
    mockCreatePlatformSchool(...args),
}));

describe("PlatformSchoolCreateForm", () => {
  afterEach(() => {
    cleanup();
    mockCreatePlatformSchool.mockReset();
  });

  it("creates a school and confirms the returned tenant", async () => {
    mockCreatePlatformSchool.mockResolvedValue({
      id: "school-2",
      name: "New School",
      school_code: "NEW-SCHOOL",
      city: "Lagos",
      state: "Lagos",
      country: "Nigeria",
      status: "ACTIVE",
      created_at: "2026-01-01T00:00:00Z",
    });

    render(<PlatformSchoolCreateForm />);
    fireEvent.change(screen.getByLabelText("School name"), {
      target: { value: "New School" },
    });
    fireEvent.change(screen.getByLabelText("School code"), {
      target: { value: "new-school" },
    });
    fireEvent.change(screen.getByLabelText("City"), {
      target: { value: "Lagos" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create school" }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "New School was added successfully.",
    );
    expect(mockCreatePlatformSchool).toHaveBeenCalledWith(
      expect.objectContaining({
        name: "New School",
        school_code: "NEW-SCHOOL",
        city: "Lagos",
      }),
    );
  });

  it("shows API failures and leaves the form available for correction", async () => {
    mockCreatePlatformSchool.mockRejectedValue(
      new Error("School code exists."),
    );

    render(<PlatformSchoolCreateForm />);
    fireEvent.change(screen.getByLabelText("School name"), {
      target: { value: "Duplicate School" },
    });
    fireEvent.change(screen.getByLabelText("School code"), {
      target: { value: "NORTH" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create school" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "School code exists.",
    );
    expect(screen.getByLabelText("School name")).toHaveValue(
      "Duplicate School",
    );
  });
});
