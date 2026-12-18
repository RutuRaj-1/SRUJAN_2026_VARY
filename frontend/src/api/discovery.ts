import { getApiBaseUrl } from "./health";
import type { DiscoverySearchResponse } from "../types/discovery";
import type { DomainSlug, SupportedLocale } from "../types/enums";

export class DiscoveryApiError extends Error {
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
    this.name = "DiscoveryApiError";
    this.status = status;
    this.retryable = retryable;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

async function parseDiscoveryError(response: Response): Promise<DiscoveryApiError> {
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
    return new DiscoveryApiError(
      response.status,
      payload.message ?? payload.detail ?? `Discovery search failed (${response.status})`,
      payload.retryable ?? retryable,
      retryAfterSeconds
    );
  } catch {
    return new DiscoveryApiError(
      response.status,
      `Discovery search failed (${response.status})`,
      retryable,
      retryAfterSeconds
    );
  }
}

export async function searchDiscoverySchemes(options: {
  sessionId: string;
  guestToken: string;
  query: string;
  languageCode: SupportedLocale;
  stateCode?: string | null;
  domainHint?: DomainSlug | null;
  limit?: number;
  signal?: AbortSignal;
}): Promise<DiscoverySearchResponse> {
  const bodyPayload: {
    query: string;
    language_code: SupportedLocale;
    state_code?: string;
    domain_hint?: DomainSlug;
    limit?: number;
  } = {
    query: options.query.trim(),
    language_code: options.languageCode,
  };

  if (options.stateCode) {
    bodyPayload.state_code = options.stateCode;
  }
  if (options.domainHint) {
    bodyPayload.domain_hint = options.domainHint;
  }
  if (typeof options.limit === "number") {
    bodyPayload.limit = options.limit;
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/discovery/search`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${options.guestToken}`,
        "X-Session-Id": options.sessionId,
      },
      body: JSON.stringify(bodyPayload),
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new DiscoveryApiError(
      0,
      "Unable to reach JANSETU discovery API. Please retry.",
      true,
      null
    );
  }

  if (!response.ok) {
    throw await parseDiscoveryError(response);
  }
  return (await response.json()) as DiscoverySearchResponse;
}
