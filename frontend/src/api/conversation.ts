import { getApiBaseUrl } from "./health";
import type {
  ConversationHistoryResponse,
  ConversationMessageRequest,
  ConversationMessageResponse,
} from "../types/conversation";
import type { SupportedLocale } from "../types/enums";

export class ConversationApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(status: number, message: string, retryable = false) {
    super(message);
    this.name = "ConversationApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

export async function fetchConversationHistory(options: {
  sessionId: string;
  guestToken: string;
  locale?: SupportedLocale;
  signal?: AbortSignal;
}): Promise<ConversationHistoryResponse> {
  const qs = options.locale ? `?locale=${encodeURIComponent(options.locale)}` : "";
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/conversation/history${qs}`, {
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
    throw new ConversationApiError(
      0,
      "Unable to restore saved conversation history.",
      true
    );
  }

  if (!response.ok) {
    const retryable = response.status === 429 || response.status >= 500;
    throw new ConversationApiError(
      response.status,
      `Conversation history failed (${response.status})`,
      retryable
    );
  }

  return (await response.json()) as ConversationHistoryResponse;
}

export async function sendConversationMessage(options: {
  sessionId: string;
  guestToken: string;
  payload: ConversationMessageRequest;
  signal?: AbortSignal;
}): Promise<ConversationMessageResponse> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    Authorization: `Bearer ${options.guestToken}`,
    "X-Session-Id": options.sessionId,
  };
  if (options.payload.client_message_id) {
    headers["Idempotency-Key"] = options.payload.client_message_id;
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/conversation/message`, {
      method: "POST",
      headers,
      body: JSON.stringify(options.payload),
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ConversationApiError(
      0,
      "Unable to reach grounded assistant right now. Please retry.",
      true
    );
  }

  if (!response.ok) {
    const retryable = response.status === 429 || response.status >= 500;
    try {
      const body = (await response.json()) as { message?: string; detail?: string };
      throw new ConversationApiError(
        response.status,
        body.message ?? body.detail ?? `Conversation API failed (${response.status})`,
        retryable
      );
    } catch (e) {
      if (e instanceof ConversationApiError) throw e;
      throw new ConversationApiError(
        response.status,
        `Conversation API failed (${response.status})`,
        retryable
      );
    }
  }

  return (await response.json()) as ConversationMessageResponse;
}
