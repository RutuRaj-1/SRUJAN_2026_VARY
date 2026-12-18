import { getApiBaseUrl } from "./health";
import type { SupportedLocale } from "../types/enums";
import type { PlanResponse, PlanTaskUpdateRequest } from "../types/planner";

export class PlansApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(status: number, message: string, retryable = false) {
    super(message);
    this.name = "PlansApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function parsePlansError(response: Response): Promise<PlansApiError> {
  const retryable = response.status === 429 || response.status >= 500;
  try {
    const payload = (await response.json()) as { message?: string; detail?: string };
    return new PlansApiError(
      response.status,
      payload.message ?? payload.detail ?? `Planner API request failed (${response.status})`,
      retryable
    );
  } catch {
    return new PlansApiError(
      response.status,
      `Planner API request failed (${response.status})`,
      retryable
    );
  }
}

export async function generateApplicationPlan(options: {
  sessionId: string;
  guestToken: string;
  schemeId?: string | null;
  locale: SupportedLocale;
  forceRegenerate?: boolean;
  idempotencyKey?: string;
  signal?: AbortSignal;
}): Promise<PlanResponse> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    Authorization: `Bearer ${options.guestToken}`,
    "X-Session-Id": options.sessionId,
  };
  if (options.idempotencyKey) {
    headers["Idempotency-Key"] = options.idempotencyKey;
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/plans/generate`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        scheme_id: options.schemeId ?? undefined,
        locale: options.locale,
        force_regenerate: Boolean(options.forceRegenerate),
      }),
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new PlansApiError(0, "Unable to reach application planner service. Please retry.", true);
  }

  if (!response.ok) {
    throw await parsePlansError(response);
  }
  return (await response.json()) as PlanResponse;
}

export async function fetchCurrentApplicationPlan(options: {
  sessionId: string;
  guestToken: string;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<PlanResponse> {
  const qs = new URLSearchParams({ locale: options.locale });
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/plans/current?${qs.toString()}`, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${options.guestToken}`,
        "X-Session-Id": options.sessionId,
      },
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new PlansApiError(0, "Unable to load application plan. Please retry.", true);
  }

  if (!response.ok) {
    throw await parsePlansError(response);
  }
  return (await response.json()) as PlanResponse;
}

export async function updatePlanTaskProgress(options: {
  sessionId: string;
  guestToken: string;
  planId: string;
  taskId: string;
  payload: PlanTaskUpdateRequest;
  signal?: AbortSignal;
}): Promise<PlanResponse> {
  let response: Response;
  try {
    response = await fetch(
      `${getApiBaseUrl()}/api/v1/plans/${encodeURIComponent(options.planId)}/tasks/${encodeURIComponent(options.taskId)}`,
      {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          Authorization: `Bearer ${options.guestToken}`,
          "X-Session-Id": options.sessionId,
        },
        body: JSON.stringify(options.payload),
        signal: options.signal,
      }
    );
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new PlansApiError(0, "Unable to update task progress right now. Please retry.", true);
  }

  if (!response.ok) {
    throw await parsePlansError(response);
  }
  return (await response.json()) as PlanResponse;
}
