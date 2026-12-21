"use client";

import { useEffect, useState } from "react";

import { getHealthStatus, type HealthStatus } from "@/services/health";

export function useHealthStatus() {
  const [status, setStatus] = useState<HealthStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    getHealthStatus()
      .then((health) => {
        if (active) setStatus(health);
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Unable to reach the ScholVault API.",
          );
        }
      });

    return () => {
      active = false;
    };
  }, []);

  return { error, status };
}
