import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ParentProfileForm } from "@/features/management/ParentProfileForm";

const mockApiRequest = vi.hoisted(() =>
  vi.fn<(endpoint: string, options?: RequestInit) => Promise<unknown>>(),
);

vi.mock("@/services/api", () => ({
  API_BASE_URL: "http://localhost:8000/api/v1",
  ApiError: class ApiError extends Error {},
  apiRequest: <T,>(endpoint: string, options?: RequestInit) =>
    mockApiRequest(endpoint, options) as Promise<T>,
}));

const profile = {
  id: "user-1",
  first_name: "John",
  last_name: "Smart",
  email: "john@example.test",
  phone_number: "+2348000000000",
  profile_photo: "",
  email_verified: true,
  is_active: true,
  is_superuser: false,
  active_school: { id: "school-1", name: "North School" },
  roles: ["PARENT"],
};

describe("ParentProfileForm", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockImplementation((endpoint, options) => {
      if (endpoint === "/auth/me/" && !options?.method) {
        return Promise.resolve(profile);
      }
      if (endpoint === "/auth/me/" && options?.method === "PATCH") {
        const body = options.body;
        return Promise.resolve({
          ...profile,
          first_name:
            body instanceof FormData
              ? String(body.get("first_name"))
              : profile.first_name,
          phone_number:
            body instanceof FormData
              ? String(body.get("phone_number"))
              : profile.phone_number,
        });
      }
      return Promise.reject(new Error(`Unexpected API request: ${endpoint}`));
    });
  });

  afterEach(() => {
    cleanup();
  });

  it("shows readable account details instead of raw profile JSON", async () => {
    render(<ParentProfileForm />);

    expect(await screen.findByLabelText("First name")).toHaveValue("John");
    expect(screen.getByLabelText("Last name")).toHaveValue("Smart");
    expect(screen.getByLabelText("Phone number")).toHaveValue("+2348000000000");
    expect(screen.getByText("North School")).toBeInTheDocument();
    expect(screen.getByText("Parent")).toBeInTheDocument();
    expect(screen.queryByText("memberships")).not.toBeInTheDocument();
    expect(screen.queryByText("user-1")).not.toBeInTheDocument();
  });

  it("saves editable profile fields through the profile API", async () => {
    render(<ParentProfileForm />);

    fireEvent.change(await screen.findByLabelText("First name"), {
      target: { value: "John Michael" },
    });
    fireEvent.change(screen.getByLabelText("Phone number"), {
      target: { value: "+2348111111111" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Your profile has been updated.",
    );
    await waitFor(() => {
      const patchCall = mockApiRequest.mock.calls.find(
        ([endpoint, options]) =>
          endpoint === "/auth/me/" && options?.method === "PATCH",
      );
      expect(patchCall).toBeDefined();
      const body = patchCall?.[1]?.body;
      expect(body).toBeInstanceOf(FormData);
      if (!(body instanceof FormData)) {
        throw new Error("Profile update should use multipart form data.");
      }
      expect(body.get("first_name")).toBe("John Michael");
      expect(body.get("phone_number")).toBe("+2348111111111");
    });
  });
});
