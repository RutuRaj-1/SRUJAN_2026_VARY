import { getApiBaseUrl } from "./health";
import type {
  ApplicationReadinessResponse,
  ApplicationStatusResponse,
  StatusEventCreateRequest,
  SubmissionConfirmRequest,
} from "../types/application";
import type { SupportedLocale } from "../types/enums";

export class ApplicationApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(status: number, message: string, retryable = false) {
    super(message);
    this.name = "ApplicationApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function parseAppError(response: Response): Promise<ApplicationApiError> {
  const retryable = response.status === 429 || response.status >= 500;
  try {
    const body = (await response.json()) as { message?: string; detail?: string };
    return new ApplicationApiError(
      response.status,
      body.message ?? body.detail ?? `Application API failed (${response.status})`,
      retryable
    );
  } catch {
    return new ApplicationApiError(
      response.status,
      `Application API failed (${response.status})`,
      retryable
    );
  }
}

export async function fetchApplicationReadiness(options: {
  sessionId: string;
  guestToken: string;
  schemeId?: string | null;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<ApplicationReadinessResponse> {
  const qs = new URLSearchParams({ locale: options.locale });
  if (options.schemeId) {
    qs.set("scheme_id", options.schemeId);
  }
  const response = await fetch(`${getApiBaseUrl()}/api/v1/application/readiness?${qs.toString()}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    signal: options.signal,
  });
  if (!response.ok) {
    throw await parseAppError(response);
  }
  return (await response.json()) as ApplicationReadinessResponse;
}

export async function submitApplicationConfirmation(options: {
  sessionId: string;
  guestToken: string;
  payload: SubmissionConfirmRequest;
  signal?: AbortSignal;
}): Promise<ApplicationStatusResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/application/submission`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    body: JSON.stringify(options.payload),
    signal: options.signal,
  });
  if (!response.ok) {
    throw await parseAppError(response);
  }
  return (await response.json()) as ApplicationStatusResponse;
}

export async function fetchApplicationStatus(options: {
  sessionId: string;
  guestToken: string;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<ApplicationStatusResponse> {
  const qs = new URLSearchParams({ locale: options.locale });
  const response = await fetch(`${getApiBaseUrl()}/api/v1/application/status?${qs.toString()}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    signal: options.signal,
  });
  if (!response.ok) {
    throw await parseAppError(response);
  }
  return (await response.json()) as ApplicationStatusResponse;
}

export async function submitStatusEvent(options: {
  sessionId: string;
  guestToken: string;
  payload: StatusEventCreateRequest;
  signal?: AbortSignal;
}): Promise<ApplicationStatusResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/application/status-events`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    body: JSON.stringify(options.payload),
    signal: options.signal,
  });
  if (!response.ok) {
    throw await parseAppError(response);
  }
  return (await response.json()) as ApplicationStatusResponse;
}
