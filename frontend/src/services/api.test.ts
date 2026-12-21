import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiRequest, clearCsrfToken } from "@/services/api";

describe("apiRequest", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    clearCsrfToken();
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("uses credentials and the in-memory CSRF token for state-changing requests", async () => {
    fetchMock
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrfToken: "csrf-value" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ message: "ok" }), { status: 200 }),
      );

    await expect(
      apiRequest<{ message: string }>("/auth/register/parent/", {
        method: "POST",
        body: JSON.stringify({ first_name: "Ada" }),
      }),
    ).resolves.toEqual({ message: "ok" });

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining("/auth/csrf/"),
      expect.objectContaining({ credentials: "include" }),
    );
    const requestOptions = fetchMock.mock.calls[1]?.[1];
    expect(requestOptions?.credentials).toBe("include");
    expect(new Headers(requestOptions?.headers).get("X-CSRFToken")).toBe(
      "csrf-value",
    );
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("refreshes once and retries a request without exposing tokens", async () => {
    fetchMock
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "Unauthorized" }), {
          status: 401,
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrfToken: "csrf-value" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(new Response(null, { status: 200 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ id: "user-id" }), { status: 200 }),
      );

    await expect(apiRequest<{ id: string }>("/auth/me/")).resolves.toEqual({
      id: "user-id",
    });

    expect(fetchMock).toHaveBeenCalledTimes(4);
    expect(String(fetchMock.mock.calls[2]?.[0])).toContain("/auth/refresh/");
    expect(String(fetchMock.mock.calls[3]?.[0])).toContain("/auth/me/");
  });
});
