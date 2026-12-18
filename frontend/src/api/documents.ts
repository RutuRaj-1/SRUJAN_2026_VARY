import { getApiBaseUrl } from "./health";
import type { DependencyResolutionResponse } from "../types/dependencyGraph";
import type {
  DocumentCheckSubmitRequest,
  DocumentRequirementsResponse,
  OcrExtractionPreviewResponse,
} from "../types/documentChecks";
import type { SupportedLocale } from "../types/enums";

export class DocumentsApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(status: number, message: string, retryable = false) {
    super(message);
    this.name = "DocumentsApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function parseDocumentsError(response: Response): Promise<DocumentsApiError> {
  const retryable = response.status === 429 || response.status >= 500;
  try {
    const payload = (await response.json()) as { message?: string; detail?: string };
    return new DocumentsApiError(
      response.status,
      payload.message ?? payload.detail ?? `Document API request failed (${response.status})`,
      retryable
    );
  } catch {
    return new DocumentsApiError(
      response.status,
      `Document API request failed (${response.status})`,
      retryable
    );
  }
}

export async function fetchDocumentRequirements(options: {
  sessionId: string;
  guestToken: string;
  schemeId?: string | null;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<DocumentRequirementsResponse> {
  const qs = new URLSearchParams({ locale: options.locale });
  if (options.schemeId) {
    qs.set("scheme_id", options.schemeId);
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/documents/requirements?${qs.toString()}`, {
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
    throw new DocumentsApiError(0, "Unable to reach document readiness service. Please retry.", true);
  }

  if (!response.ok) {
    throw await parseDocumentsError(response);
  }
  return (await response.json()) as DocumentRequirementsResponse;
}

export async function submitDocumentCheck(options: {
  sessionId: string;
  guestToken: string;
  payload: DocumentCheckSubmitRequest;
  signal?: AbortSignal;
}): Promise<DocumentRequirementsResponse> {
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/documents/check`, {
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
    throw new DocumentsApiError(0, "Unable to save document check right now. Please retry.", true);
  }

  if (!response.ok) {
    throw await parseDocumentsError(response);
  }
  return (await response.json()) as DocumentRequirementsResponse;
}

export async function extractDocumentOcrPreview(options: {
  sessionId: string;
  guestToken: string;
  documentTypeId: string;
  file: File;
  signal?: AbortSignal;
}): Promise<OcrExtractionPreviewResponse> {
  const form = new FormData();
  form.append("document_type_id", options.documentTypeId);
  form.append("file", options.file, options.file.name);

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/documents/ocr-extract`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${options.guestToken}`,
        "X-Session-Id": options.sessionId,
      },
      body: form,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new DocumentsApiError(0, "Unable to run local OCR extraction right now.", true);
  }

  if (!response.ok) {
    throw await parseDocumentsError(response);
  }
  return (await response.json()) as OcrExtractionPreviewResponse;
}

export async function fetchDocumentDependencyResolution(options: {
  sessionId: string;
  guestToken: string;
  schemeId?: string | null;
  locale: SupportedLocale;
  signal?: AbortSignal;
}): Promise<DependencyResolutionResponse> {
  const qs = new URLSearchParams({ locale: options.locale });
  if (options.schemeId) {
    qs.set("scheme_id", options.schemeId);
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}/api/v1/documents/resolution?${qs.toString()}`, {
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
    throw new DocumentsApiError(
      0,
      "Unable to reach document dependency resolution service. Please retry.",
      true
    );
  }

  if (!response.ok) {
    throw await parseDocumentsError(response);
  }
  return (await response.json()) as DependencyResolutionResponse;
}
