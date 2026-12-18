import { getApiBaseUrl } from "./health";
import type {
  EligibilityEvaluateResponse,
  QuestionnaireStateResponse,
  SubmitAnswerRequest,
} from "../types/eligibility";
import type { SupportedLocale } from "../types/enums";

export class EligibilityApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;
  readonly retryAfterSeconds: number | null;

  constructor(
    status: number,
    message: string,
    retryable = false,
    retryAfterSeconds: number | null = null
  ) {
    super(message);
    this.name = "EligibilityApiError";
    this.status = status;
    this.retryable = retryable;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

async function parseEligibilityError(response: Response): Promise<EligibilityApiError> {
  const retryAfterHeader = response.headers.get("Retry-After");
  const parsedRetry = retryAfterHeader ? Number.parseInt(retryAfterHeader, 10) : NaN;
  const retryAfterSeconds = Number.isFinite(parsedRetry) && parsedRetry > 0 ? parsedRetry : null;
  const retryable = response.status === 429 || response.status >= 500;

  try {
    const payload = (await response.json()) as {
      message?: string;
      detail?: string;
      retryable?: boolean;
    };
    return new EligibilityApiError(
      response.status,
      payload.message ?? payload.detail ?? `Eligibility request failed (${response.status})`,
      payload.retryable ?? retryable,
      retryAfterSeconds
    );
  } catch {
    return new EligibilityApiError(
      response.status,
      `Eligibility request failed (${response.status})`,
      retryable,
      retryAfterSeconds
    );
  }
}

export async function fetchEligibilityQuestions(options: {
  sessionId: string;
  guestToken: string;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<QuestionnaireStateResponse> {
  let response: Response;
  try {
    const qs = new URLSearchParams({ locale: options.locale });
    response = await fetch(
      `${getApiBaseUrl()}/api/v1/eligibility/questions?${qs.toString()}`,
      {
        method: "GET",
        headers: {
          Accept: "application/json",
          Authorization: `Bearer ${options.guestToken}`,
          "X-Session-Id": options.sessionId,
        },
        signal: options.signal,
      }
    );
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new EligibilityApiError(
      0,
      "Unable to reach eligibility questionnaire service. Please retry.",
      true
    );
  }

  if (!response.ok) {
    throw await parseEligibilityError(response);
  }
  return (await response.json()) as QuestionnaireStateResponse;
}

export async function submitEligibilityAnswer(options: {
  sessionId: string;
  guestToken: string;
  payload: SubmitAnswerRequest;
  signal?: AbortSignal;
}): Promise<QuestionnaireStateResponse> {
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/eligibility/answers`, {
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
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new EligibilityApiError(
      0,
      "Unable to save your answer right now. Please retry.",
      true
    );
  }

  if (!response.ok) {
    throw await parseEligibilityError(response);
  }
  return (await response.json()) as QuestionnaireStateResponse;
}

export async function evaluateEligibility(options: {
  sessionId: string;
  guestToken: string;
  schemeIds?: string[];
  signal?: AbortSignal;
}): Promise<EligibilityEvaluateResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/eligibility/evaluate`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    body: JSON.stringify(
      options.schemeIds ? { scheme_ids: options.schemeIds } : {}
    ),
    signal: options.signal,
  });

  if (!response.ok) {
    throw await parseEligibilityError(response);
  }
  return (await response.json()) as EligibilityEvaluateResponse;
}
