import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ContactInquiryForm } from "@/features/public-site/ContactInquiryForm";

const mockApiRequest = vi.hoisted(() => vi.fn());

vi.mock("@/services/api", () => ({
  ApiError: class ApiError extends Error {},
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

describe("ContactInquiryForm", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("sends a consented enquiry to the backend and reports success", async () => {
    mockApiRequest.mockResolvedValue({});
    render(<ContactInquiryForm />);

    fireEvent.change(screen.getByLabelText("Full name *"), {
      target: { value: "Amina Example" },
    });
    fireEvent.change(screen.getByLabelText("Work email *"), {
      target: { value: "amina@example.test" },
    });
    fireEvent.change(screen.getByLabelText("School or organisation *"), {
      target: { value: "North School" },
    });
    fireEvent.change(screen.getByLabelText("Your role *"), {
      target: { value: "School administrator" },
    });
    fireEvent.change(screen.getByLabelText("Enquiry type *"), {
      target: { value: "Sales and onboarding" },
    });
    fireEvent.change(screen.getByLabelText("Message *"), {
      target: { value: "Please contact me about onboarding." },
    });
    fireEvent.click(
      screen.getByRole("checkbox", {
        name: /I agree to have the details in this enquiry/,
      }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Send Enquiry" }));

    expect(
      await screen.findByText("Your enquiry has been sent. We’ll be in touch."),
    ).toBeInTheDocument();
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/contact/",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          name: "Amina Example",
          email: "amina@example.test",
          organisation: "North School",
          role: "School administrator",
          enquiry_type: "Sales and onboarding",
          message: "Please contact me about onboarding.",
          consent: true,
        }),
      }),
    );
  });
});
