import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ContactInquiryForm } from "@/features/public-site/ContactInquiryForm";

describe("ContactInquiryForm", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllEnvs();
  });

  it("reports that delivery is not configured instead of claiming submission", () => {
    vi.stubEnv("NEXT_PUBLIC_CONTACT_EMAIL", "");
    render(<ContactInquiryForm />);

    const form = screen
      .getByRole("button", { name: "Prepare Enquiry" })
      .closest("form");
    if (!form) {
      throw new Error("Contact form was not rendered.");
    }
    fireEvent.submit(form);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Online enquiry delivery is not configured",
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
