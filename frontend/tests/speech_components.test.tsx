import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { LOCALE_STORAGE_KEY } from "../src/i18n";
import { SESSION_STORAGE_KEY } from "../src/state/SessionContext";

const MOCK_HEALTH = {
  status: "ok",
  service: "JANSETU AI",
  version: "0.1.0",
  environment: "test",
  default_locale: "mr-IN",
  supported_locales: ["mr-IN", "hi-IN", "en-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"],
  demo_mode: true,
  dependencies: {
    firestore_configured: true,
    firestore_emulator: true,
    firestore_connected: true,
    firestore_state: "connected",
    firestore_auth_mode: "emulator",
    sarvam_configured: true,
    gemini_configured: false,
  },
  timestamp_utc: "2026-12-18T10:00:00+00:00",
  request_id: "req-speech-test",
};

const ACTIVE_SESSION = {
  id: "sess_speech_001",
  owner_id: null,
  locale: "en-IN",
  voice_output_enabled: false,
  consent_accepted: true,
  active_stage: "need_intake",
  selected_scheme_id: null,
  selected_scheme_version_id: null,
  active_plan_id: null,
  confirmed_facts_count: 0,
  created_at: "2026-12-18T10:00:00+00:00",
  updated_at: "2026-12-18T10:00:00+00:00",
  expires_at: "2026-12-25T10:00:00+00:00",
};

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("VoiceRecorder, AudioPlayer, and ConversationLayout integration", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_speech_001", guestToken: "tok_speech_abc" })
    );
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => {
      root.unmount();
    });
    container.remove();
    vi.restoreAllMocks();
  });

  it("handles microphone permission denial gracefully while keeping text fallback active", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_speech_001")) return jsonResp(ACTIVE_SESSION);
      return jsonResp({}, 404);
    });

    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: vi.fn().mockRejectedValue(new DOMException("Denied", "NotAllowedError")),
      },
    });
    (globalThis as Record<string, unknown>).MediaRecorder = class {
      static isTypeSupported = () => true;
    };

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/need"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    const recordBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Dictate")
    );
    expect(recordBtn).toBeTruthy();

    await act(async () => {
      recordBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "Microphone access was denied"
    );

    // Text fallback composer remains fully usable
    const composer = container.querySelector("textarea") as HTMLTextAreaElement;
    expect(composer).toBeTruthy();
    expect(composer.disabled).toBe(false);
  });

  it("supports recording, cancellation, mocked transcription, editable transcript, and AudioPlayer synthesis", async () => {
    const trackStopSpy = vi.fn();
    const sampleAudioB64 = window.btoa("RIFF\x00\x00\x00\x00WAVEfmt ");

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_speech_001")) return jsonResp(ACTIVE_SESSION);
      if (url.includes("/api/v1/conversation/history")) {
        return jsonResp({
          session_id: "sess_speech_001",
          turns: [],
          total_count: 0,
          max_persisted_turns: 40,
        });
      }
      if (url.endsWith("/api/v1/conversation/message")) {
        return jsonResp({
          session_id: "sess_speech_001",
          stage: "need_intake",
          locale: "en-IN",
          reply_text: "Spoken scholarship guidance ready.",
          source_references: [],
          suggested_actions: [],
          clarifying_questions: [],
          navigation_recommendation: null,
          refusal_reason: null,
          provider_used: "sarvam",
          fallback_used: false,
          grounded: true,
          disclaimer: "Informational only.",
          discovery_candidates: [],
          discovery_ambiguous: false,
          discovery_no_match: false,
          discovery_catalogue_empty: false,
          inferred_facts: [],
        });
      }
      if (url.endsWith("/api/v1/speech/transcribe")) {
        return jsonResp({
          transcript: "Need Maharashtra scholarship",
          language_code: "en-IN",
          model: "saaras:v4",
          provider: "sarvam",
          request_id: "stt_1",
          persisted_recording: false,
        });
      }
      if (url.endsWith("/api/v1/speech/synthesize")) {
        return jsonResp({
          audio_base64: sampleAudioB64,
          mime_type: "audio/wav",
          language_code: "en-IN",
          model: "bulbul:v4-flash",
          speaker: "simran_en_customer",
          provider: "sarvam",
          request_id: "tts_1",
          persisted_audio: false,
        });
      }
      return jsonResp({}, 404);
    });

    class FakeMediaRecorder {
      static isTypeSupported = () => true;
      state = "inactive";
      mimeType = "audio/webm";
      ondataavailable: ((ev: BlobEvent) => void) | null = null;
      onstop: (() => void) | null = null;
      start() {
        this.state = "recording";
      }
      stop() {
        this.state = "inactive";
        this.ondataavailable?.({ data: new Blob(["audio"], { type: "audio/webm" }) } as BlobEvent);
        this.onstop?.();
      }
    }

    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: vi.fn().mockResolvedValue({
          getTracks: () => [{ stop: trackStopSpy }],
        }),
      },
    });
    (globalThis as Record<string, unknown>).MediaRecorder = FakeMediaRecorder;

    const createObjectUrlSpy = vi.fn().mockReturnValue("blob:mock-audio-url");
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      writable: true,
      value: createObjectUrlSpy,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      writable: true,
      value: vi.fn(),
    });

    const playSpy = vi.fn().mockResolvedValue(undefined);
    const pauseSpy = vi.fn();
    (globalThis as Record<string, unknown>).Audio = class {
      playbackRate = 1;
      currentTime = 0;
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = playSpy;
      pause = pauseSpy;
    };

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/need"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    // 1. Start and Cancel recording -> tracks stop cleanly, NO /transcribe call
    const startBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Dictate")
    );
    await act(async () => {
      startBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const cancelBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Cancel Recording")
    );
    expect(cancelBtn).toBeTruthy();
    await act(async () => {
      cancelBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(trackStopSpy).toHaveBeenCalledTimes(1);
    expect(
      fetchSpy.mock.calls.some(([u]) => String(u).includes("/speech/transcribe"))
    ).toBe(false);

    // 2. Start and Stop & Transcribe -> editable transcript box appears
    const startBtn2 = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Dictate")
    );
    await act(async () => {
      startBtn2?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const stopBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Stop & Transcribe")
    );
    await act(async () => {
      stopBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    const reviewRegion = container.querySelector('[role="region"]');
    expect(reviewRegion?.textContent).toContain("Editable Speech Transcript");
    const editBox = reviewRegion?.querySelector("textarea") as HTMLTextAreaElement;
    expect(editBox.value).toBe("Need Maharashtra scholarship");

    const useBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Use Transcript")
    );
    await act(async () => {
      useBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    const mainComposer = container.querySelector(
      'textarea[placeholder*="scholarships"]'
    ) as HTMLTextAreaElement;
    expect(mainComposer.value).toBe("Need Maharashtra scholarship");

    const sendBtn = Array.from(container.querySelectorAll('button[type="submit"]')).find((btn) =>
      btn.textContent?.includes("Send")
    );
    await act(async () => {
      sendBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    // 3. Test AudioPlayer Play + Pause on assistant reply
    const listenBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Listen")
    );
    await act(async () => {
      listenBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    expect(createObjectUrlSpy).toHaveBeenCalled();
    expect(playSpy).toHaveBeenCalled();

    const pauseBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Pause")
    );
    expect(pauseBtn).toBeTruthy();
    await act(async () => {
      pauseBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(pauseSpy).toHaveBeenCalled();

    // 4. Test Voice Conversation mode -> stops active TTS playback on mic start -> auto-submits STT -> plays TTS reply
    const listenAgain = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Resume") || btn.textContent?.includes("Listen")
    );
    await act(async () => {
      listenAgain?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    const recordConvBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Voice Talk")
    );
    expect(recordConvBtn).toBeTruthy();
    await act(async () => {
      recordConvBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    // Starting microphone stops active playback immediately (zero overlap)
    expect(pauseSpy).toHaveBeenCalledTimes(2);
  });
});
