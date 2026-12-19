import type { HealthResponse } from "../types/health";

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return configured ? configured.replace(/\/+$/, "") : "";
}

export async function fetchHealth(signal?: AbortSignal, probe = false): Promise<HealthResponse> {
  const baseUrl = getApiBaseUrl();
  const suffix = probe ? "?probe=true" : "";
  const response = await fetch(`${baseUrl}/api/v1/health${suffix}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`);
  }

  return (await response.json()) as HealthResponse;
}
