import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { PricingCycle } from "@/features/public-site/PricingCycle";

describe("PricingCycle", () => {
  afterEach(cleanup);

  it("changes the displayed billing cadence without inventing a price", () => {
    render(<PricingCycle />);

    fireEvent.click(screen.getByRole("radio", { name: "annual" }));

    expect(screen.getByText(/Annual billing selected/)).toBeInTheDocument();
    expect(screen.getAllByText("Annual billing option")).toHaveLength(3);
    expect(screen.getAllByText("Contact for pricing")).toHaveLength(3);
  });
});
