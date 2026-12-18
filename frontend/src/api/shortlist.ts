import { getApiBaseUrl } from "./health";
import type { SupportedLocale } from "../types/enums";
import type { SchemeDetailsResponse } from "../types/schemeDetails";
import type {
  SchemeShortlistResponse,
  SelectSchemeResponse,
} from "../types/shortlist";

export class ShortlistApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(status: number, message: string, retryable = false) {
    super(message);
    this.name = "ShortlistApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function parseShortlistError(response: Response): Promise<ShortlistApiError> {
  const retryable = response.status === 429 || response.status >= 500;
  try {
    const payload = (await response.json()) as { message?: string; detail?: string };
    return new ShortlistApiError(
      response.status,
      payload.message ?? payload.detail ?? `Shortlist request failed (${response.status})`,
      retryable
    );
  } catch {
    return new ShortlistApiError(
      response.status,
      `Shortlist request failed (${response.status})`,
      retryable
    );
  }
}

export async function fetchSchemeShortlist(options: {
  sessionId: string;
  guestToken: string;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<SchemeShortlistResponse> {
  let response: Response;
  try {
    const qs = new URLSearchParams({ locale: options.locale });
    response = await fetch(
      `${getApiBaseUrl()}/api/v1/schemes/shortlist?${qs.toString()}`,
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
    throw new ShortlistApiError(
      0,
      "Unable to reach scheme shortlist service. Please retry.",
      true
    );
  }

  if (!response.ok) {
    throw await parseShortlistError(response);
  }
  return (await response.json()) as SchemeShortlistResponse;
}

export async function selectShortlistedScheme(options: {
  sessionId: string;
  guestToken: string;
  schemeId: string;
  schemeVersionId?: string | null;
  signal?: AbortSignal;
}): Promise<SelectSchemeResponse> {
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/schemes/select`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${options.guestToken}`,
        "X-Session-Id": options.sessionId,
      },
      body: JSON.stringify({
        scheme_id: options.schemeId,
        ...(options.schemeVersionId
          ? { scheme_version_id: options.schemeVersionId }
          : {}),
      }),
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ShortlistApiError(
      0,
      "Unable to save scheme selection right now. Please retry.",
      true
    );
  }

  if (!response.ok) {
    throw await parseShortlistError(response);
  }
  return (await response.json()) as SelectSchemeResponse;
}

export async function fetchSchemeDetails(options: {
  sessionId: string;
  guestToken: string;
  schemeId: string;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<SchemeDetailsResponse> {
  let response: Response;
  try {
    const qs = new URLSearchParams({ locale: options.locale });
    response = await fetch(
      `${getApiBaseUrl()}/api/v1/schemes/${encodeURIComponent(options.schemeId)}/details?${qs.toString()}`,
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
    throw new ShortlistApiError(
      0,
      "Unable to reach scheme details service. Please retry.",
      true
    );
  }

  if (!response.ok) {
    throw await parseShortlistError(response);
  }
  return (await response.json()) as SchemeDetailsResponse;
}
