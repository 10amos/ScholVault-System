import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PagePlaceholder } from "@/components/PagePlaceholder";

describe("PagePlaceholder", () => {
  it("renders a page title and its description", () => {
    render(
      <PagePlaceholder
        description="A future home for your school-fee overview."
        title="Parent dashboard"
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Parent dashboard" }),
    ).toBeTruthy();
    expect(
      screen.getByText("A future home for your school-fee overview."),
    ).toBeTruthy();
  });
});
