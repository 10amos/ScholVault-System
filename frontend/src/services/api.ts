export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

export function apiUrl(path: string) {
  return `${API_BASE_URL}${path}`;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly body?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let csrfToken: string | null = null;
let csrfRequest: Promise<string> | null = null;

function isUnsafe(method: string) {
  return !["GET", "HEAD", "OPTIONS", "TRACE"].includes(method.toUpperCase());
}

function sessionExpired() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("scholvault:session-expired"));
  }
}

async function getCsrfToken() {
  if (csrfToken) {
    return csrfToken;
  }
  if (csrfRequest) {
    return csrfRequest;
  }
  csrfRequest = (async () => {
    const response = await fetch(apiUrl("/auth/csrf/"), {
      method: "GET",
      credentials: "include",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      throw new ApiError("Unable to initialize request security.", response.status);
    }
    const payload = (await response.json()) as { csrfToken: string };
    csrfToken = payload.csrfToken;
    return csrfToken;
  })();
  try {
    return await csrfRequest;
  } finally {
    csrfRequest = null;
  }
}

async function refreshSession() {
  const token = await getCsrfToken();
  const response = await fetch(apiUrl("/auth/refresh/"), {
    method: "POST",
    credentials: "include",
    headers: {
      Accept: "application/json",
      "X-CSRFToken": token,
    },
  });
  return response.ok;
}

function getErrorMessage(body: unknown, status: number) {
  if (body && typeof body === "object") {
    const values = Object.values(body);
    for (const value of values) {
      if (typeof value === "string" && value.length > 0) {
        return value;
      }
      if (Array.isArray(value)) {
        const message = value.find(
          (item): item is string => typeof item === "string",
        );
        if (message) {
          return message;
        }
      }
    }
  }
  return `Request failed with status ${status}.`;
}

async function throwApiError(response: Response): Promise<never> {
  let body: unknown;
  try {
    body = await response.json();
  } catch (error) {
    if (!(error instanceof SyntaxError)) {
      throw error;
    }
  }
  throw new ApiError(getErrorMessage(body, response.status), response.status, body);
}

async function request<T>(
  path: string,
  init: RequestInit,
  allowRefresh: boolean,
): Promise<T> {
  const method = init.method ?? "GET";
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (
    init.body &&
    !(typeof FormData !== "undefined" && init.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }
  if (isUnsafe(method)) {
    headers.set("X-CSRFToken", await getCsrfToken());
  }

  const response = await fetch(apiUrl(path), {
    ...init,
    method,
    headers,
    credentials: "include",
  });

  const excludedPaths = [
    "/auth/login/",
    "/auth/logout/",
    "/auth/refresh/",
    "/auth/csrf/",
  ];
  if (
    response.status === 401 &&
    allowRefresh &&
    !excludedPaths.includes(path) &&
    (await refreshSession())
  ) {
    return request<T>(path, init, false);
  }
  if (response.status === 401 && allowRefresh && !excludedPaths.includes(path)) {
    sessionExpired();
  }
  if (!response.ok) {
    return throwApiError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  return request<T>(path, init, true);
}

export function clearCsrfToken() {
  csrfToken = null;
}
