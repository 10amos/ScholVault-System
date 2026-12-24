import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SchoolSettingsForm } from "@/features/management/SchoolSettingsForm";

const mockApiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {},
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

describe("SchoolSettingsForm", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockImplementation(
      (endpoint: string, options?: { method?: string }) => {
        if (endpoint === "/schools/profile/" && !options?.method) {
          return Promise.resolve({
            name: "North School",
            email: null,
            phone_number: null,
            address: null,
            city: null,
            state: null,
            country: null,
          });
        }
        if (endpoint === "/schools/settings/" && !options?.method) {
          return Promise.resolve({
            currency: "NGN",
            timezone: "Africa/Lagos",
            payment_grace_period: 0,
            invoice_number_prefix: "INV",
            invoice_due_days: 14,
            admission_number_prefix: "",
            auto_generate_admission_numbers: true,
          });
        }
        if (options?.method === "PATCH") {
          return Promise.resolve({});
        }
        return Promise.reject(new Error(`Unexpected API request: ${endpoint}`));
      },
    );
  });

  afterEach(() => {
    cleanup();
  });

  it("normalizes nullable profile fields before displaying and saving them", async () => {
    render(<SchoolSettingsForm />);

    expect(await screen.findByLabelText("email")).toHaveValue("");
    expect(screen.getByLabelText("phone number")).toHaveValue("");
    expect(screen.getByLabelText("address")).toHaveValue("");

    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    await screen.findByText("School profile and settings saved.");

    expect(mockApiRequest).toHaveBeenCalledWith(
      "/schools/profile/",
      expect.objectContaining({
        method: "PATCH",
        body: JSON.stringify({
          name: "North School",
          email: "",
          phone_number: "",
          address: "",
          city: "",
          state: "",
          country: "",
        }),
      }),
    );
  });
});
