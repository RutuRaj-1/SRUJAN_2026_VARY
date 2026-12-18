import { getApiBaseUrl } from "./health";
import type { DomainSlug, SupportedLocale, WorkflowStage } from "../types/enums";

export interface SessionPublicView {
  id: string;
  owner_id?: string | null;
  locale: SupportedLocale;
  voice_output_enabled: boolean;
  consent_accepted: boolean;
  active_stage: WorkflowStage;
  confirmed_need_query?: string | null;
  confirmed_domain_id?: DomainSlug | null;
  confirmed_state_code?: string | null;
  candidate_scheme_ids?: string[];
  candidate_scheme_version_ids?: string[];
  skipped_fact_keys?: string[];
  selected_scheme_id?: string | null;
  selected_scheme_version_id?: string | null;
  active_plan_id?: string | null;
  confirmed_facts_count: number;
  created_at: string;
  updated_at: string;
  expires_at: string;
}

export interface SessionCreatePayload {
  locale: SupportedLocale;
  voice_output_enabled: boolean;
  consent_accepted: boolean;
  active_stage?: WorkflowStage;
}

export interface SessionUpdatePayload {
  locale?: SupportedLocale;
  voice_output_enabled?: boolean;
  consent_accepted?: boolean;
  active_stage?: WorkflowStage;
  confirmed_need_query?: string | null;
  confirmed_domain_id?: DomainSlug | null;
  confirmed_state_code?: string | null;
  candidate_scheme_ids?: string[];
  candidate_scheme_version_ids?: string[];
  skipped_fact_keys?: string[];
  selected_scheme_id?: string | null;
  selected_scheme_version_id?: string | null;
}

export interface SessionCreateResponse {
  session: SessionPublicView;
  guest_token: string;
}

export interface SessionDeleteResponse {
  deleted: boolean;
  session_id: string;
}

export class SessionApiError extends Error {
  readonly status: number;
  readonly code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = "SessionApiError";
    this.status = status;
    this.code = code;
  }
}

async function parseErrorResponse(response: Response): Promise<SessionApiError> {
  try {
    const payload = (await response.json()) as {
      message?: string;
      detail?: string;
      code?: string;
    };
    const msg = payload.message ?? payload.detail ?? `Request failed with status ${response.status}`;
    return new SessionApiError(response.status, msg, payload.code);
  } catch {
    return new SessionApiError(response.status, `Request failed with status ${response.status}`);
  }
}

export async function createGuestSession(
  payload: SessionCreatePayload,
  signal?: AbortSignal
): Promise<SessionCreateResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/sessions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  return (await response.json()) as SessionCreateResponse;
}

export async function getGuestSession(
  sessionId: string,
  guestToken: string,
  signal?: AbortSignal
): Promise<SessionPublicView> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${guestToken}`,
      },
      signal,
    }
  );

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  return (await response.json()) as SessionPublicView;
}

export async function updateGuestSession(
  sessionId: string,
  guestToken: string,
  payload: SessionUpdatePayload,
  signal?: AbortSignal
): Promise<SessionPublicView> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${guestToken}`,
      },
      body: JSON.stringify(payload),
      signal,
    }
  );

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  return (await response.json()) as SessionPublicView;
}

export async function deleteGuestSession(
  sessionId: string,
  guestToken: string,
  signal?: AbortSignal
): Promise<SessionDeleteResponse> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/v1/sessions/${encodeURIComponent(sessionId)}`,
    {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${guestToken}`,
      },
      signal,
    }
  );

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
  return (await response.json()) as SessionDeleteResponse;
}
