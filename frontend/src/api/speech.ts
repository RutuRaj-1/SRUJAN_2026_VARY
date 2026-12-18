import { getApiBaseUrl } from "./health";
import type { SupportedLocale } from "../types/enums";

export const MAX_AUDIO_UPLOAD_BYTES = 5 * 1024 * 1024;
export const MAX_RECORDING_SECONDS = 25;

export interface TranscribeResponse {
  transcript: string;
  language_code: SupportedLocale;
  model: string;
  provider: string;
  request_id?: string | null;
  persisted_recording: boolean;
}

export interface SynthesizeResponse {
  audio_base64: string;
  mime_type: string;
  language_code: SupportedLocale;
  model: string;
  speaker: string;
  provider: string;
  request_id?: string | null;
  persisted_audio: boolean;
}

export class SpeechApiError extends Error {
  readonly status: number;
  readonly retryable: boolean;

  constructor(status: number, message: string, retryable = false) {
    super(message);
    this.name = "SpeechApiError";
    this.status = status;
    this.retryable = retryable;
  }
}

async function parseSpeechError(response: Response): Promise<SpeechApiError> {
  const retryable = response.status === 429 || response.status >= 500;
  try {
    const payload = (await response.json()) as {
      message?: string;
      detail?: string;
      retryable?: boolean;
    };
    return new SpeechApiError(
      response.status,
      payload.message ?? payload.detail ?? `Speech request failed (${response.status})`,
      payload.retryable ?? retryable
    );
  } catch {
    return new SpeechApiError(
      response.status,
      `Speech request failed (${response.status})`,
      retryable
    );
  }
}

export async function transcribeAudioClip(options: {
  sessionId: string;
  guestToken: string;
  audioBlob: Blob;
  filename?: string;
  languageCode: SupportedLocale;
  signal?: AbortSignal;
}): Promise<TranscribeResponse> {
  if (options.audioBlob.size === 0 || options.audioBlob.size > MAX_AUDIO_UPLOAD_BYTES) {
    throw new SpeechApiError(413, "Audio clip is empty or exceeds 5 MiB limit.", false);
  }

  const form = new FormData();
  form.append("file", options.audioBlob, options.filename ?? "recording.webm");
  form.append("session_id", options.sessionId);
  form.append("language_code", options.languageCode);

  const response = await fetch(`${getApiBaseUrl()}/api/v1/speech/transcribe`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    body: form,
    signal: options.signal,
  });

  if (!response.ok) {
    throw await parseSpeechError(response);
  }
  return (await response.json()) as TranscribeResponse;
}

export async function synthesizeSpeechAudio(options: {
  sessionId: string;
  guestToken: string;
  text: string;
  languageCode: SupportedLocale;
  pace?: number;
  signal?: AbortSignal;
}): Promise<SynthesizeResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/v1/speech/synthesize`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      Authorization: `Bearer ${options.guestToken}`,
      "X-Session-Id": options.sessionId,
    },
    body: JSON.stringify({
      text: options.text,
      language_code: options.languageCode,
      pace: options.pace ?? 1.0,
    }),
    signal: options.signal,
  });

  if (!response.ok) {
    throw await parseSpeechError(response);
  }
  return (await response.json()) as SynthesizeResponse;
}

export function base64ToAudioBlobUrl(base64Audio: string, mimeType = "audio/wav"): string {
  const binary = window.atob(base64Audio);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  const blob = new Blob([bytes], { type: mimeType });
  return URL.createObjectURL(blob);
}
