import { getApiBaseUrl } from "./health";
import type {
  ConversationMessageRequest,
  ConversationMessageResponse,
} from "../types/conversation";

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

export async function sendConversationMessage(options: {
  sessionId: string;
  guestToken: string;
  payload: ConversationMessageRequest;
  signal?: AbortSignal;
}): Promise<ConversationMessageResponse> {
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/conversation/message`, {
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
