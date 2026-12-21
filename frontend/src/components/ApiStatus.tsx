"use client";

import { useHealthStatus } from "@/hooks/useHealthStatus";

export function ApiStatus() {
  const { error, status } = useHealthStatus();

  return (
    <p aria-live="polite" className="text-sm text-slate-500" role="status">
      {status
        ? `API connection: ${status.status}`
        : error
          ? `API connection unavailable: ${error}`
          : "Checking API connection..."}
    </p>
  );
}
