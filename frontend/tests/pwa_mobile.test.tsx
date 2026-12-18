import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import "../src/i18n";
import i18n from "../src/i18n";
import { PwaInstallGuide } from "../src/components/pwa/PwaInstallGuide";
import { PwaStatusBar } from "../src/components/pwa/PwaStatusBar";
import { AudioPlayer } from "../src/components/AudioPlayer/AudioPlayer";
import { SessionProvider, SESSION_STORAGE_KEY } from "../src/state/SessionContext";
import type { PwaLifecycleState } from "../src/state/usePwaLifecycle";

function makePwaState(overrides: Partial<PwaLifecycleState> = {}): PwaLifecycleState {
  return {
    isOnline: true,
    isStandalone: false,
    isIos: false,
    canInstall: false,
    needRefresh: false,
    applyingUpdate: false,
    promptInstall: vi.fn(async () => "unavailable" as const),
    applyAppUpdate: vi.fn(async () => {}),
    dismissUpdate: vi.fn(),
    ...overrides,
  };
}

describe("PWA Status, Install Guide, QR Code & Mobile Audio Fallbacks", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(async () => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    await i18n.changeLanguage("en-IN");
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => {
      root.unmount();
    });
    container.remove();
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("renders connectivity offline alert and safe update prompt while preserving saved session", async () => {
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_keep123", guestToken: "tok_keep123" })
    );
    const onRetry = vi.fn();
    const applyAppUpdate = vi.fn(async () => {});
    const pwa = makePwaState({
      isOnline: false,
      needRefresh: true,
      applyAppUpdate,
    });

    await act(async () => {
      root.render(<PwaStatusBar pwa={pwa} onRetryConnectivity={onRetry} />);
    });

    expect(container.textContent).toContain("You are currently offline");
    expect(container.textContent).toContain("A newer version of JANSETU AI is ready");

    const retryBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Retry Connection")
    );
    const updateBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Update App Safely")
    );
    expect(retryBtn).toBeTruthy();
    expect(updateBtn).toBeTruthy();

    await act(async () => {
      retryBtn!.click();
      updateBtn!.click();
    });

    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(applyAppUpdate).toHaveBeenCalledTimes(1);
    expect(window.localStorage.getItem(SESSION_STORAGE_KEY)).toContain("sess_keep123");
  });

  it("renders Android/iOS install steps, install trigger, honest localhost notice, and SVG QR when verified HTTPS URL is configured", async () => {
    const promptInstall = vi.fn(async () => "accepted" as const);
    const pwa = makePwaState({ canInstall: true, promptInstall });

    await act(async () => {
      root.render(<PwaInstallGuide pwa={pwa} />);
    });

    expect(container.textContent).toContain("Android (Chrome / Edge)");
    expect(container.textContent).toContain("iPhone / iPad (Safari)");
    expect(container.textContent).toContain("QR installation code activates automatically");

    const installBtn = Array.from(container.querySelectorAll("button")).find((btn) =>
      btn.textContent?.includes("Install App")
    );
    expect(installBtn).toBeTruthy();
    await act(async () => {
      installBtn!.click();
    });
    expect(promptInstall).toHaveBeenCalledTimes(1);

    // Render with verified HTTPS URL and verify inline SVG QR generation
    await act(async () => {
      root.render(
        <PwaInstallGuide pwa={makePwaState()} appUrl="https://jansetu.example.gov.in" />
      );
      await new Promise((r) => setTimeout(r, 40));
    });

    expect(container.textContent).toContain("https://jansetu.example.gov.in");
    expect(container.querySelector("svg")).toBeTruthy();
  });

  it("falls back cleanly to tap-to-play paused state when mobile browser rejects autoplay with NotAllowedError", async () => {
    const mockSession = {
      id: "sess_audio_mob1",
      owner_id: null,
      locale: "en-IN",
      voice_output_enabled: true,
      consent_accepted: true,
      active_stage: "need_intake",
      confirmed_need_query: null,
      confirmed_domain_id: null,
      confirmed_state_code: null,
      candidate_scheme_ids: [],
      candidate_scheme_version_ids: [],
      selected_scheme_id: null,
      selected_scheme_version_id: null,
      active_plan_id: null,
      confirmed_facts_count: 0,
      created_at: "2026-12-18T10:00:00+00:00",
      updated_at: "2026-12-18T10:00:00+00:00",
      expires_at: "2026-12-25T10:00:00+00:00",
    };
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: mockSession.id, guestToken: "tok_mob1" })
    );

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/health")) {
        return new Response(
          JSON.stringify({
            status: "ok",
            service: "JANSETU AI",
            version: "0.1.0",
            environment: "test",
            default_locale: "en-IN",
            supported_locales: ["mr-IN", "hi-IN", "en-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"],
            demo_mode: false,
            dependencies: {
              firestore_configured: true,
              firestore_emulator: false,
              firestore_connected: true,
              firestore_state: "connected",
              firestore_auth_mode: "service_account",
              sarvam_configured: true,
              gemini_configured: true,
            },
            timestamp_utc: "2026-12-18T10:00:00+00:00",
            request_id: "req-mob",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      if (url.includes(`/api/v1/sessions/${mockSession.id}`)) {
        return new Response(JSON.stringify(mockSession), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/v1/speech/synthesize")) {
        return new Response(
          JSON.stringify({
            audio_base64: "UklGRiQAAABXQVZFZm10IBAAAAABAAEA",
            mime_type: "audio/wav",
            locale: "en-IN",
            model_used: "bulbul:v4-flash",
            speaker_used: "simran_en_customer",
            persisted_audio: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      }
      return new Response("{}", { status: 404 });
    });

    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: vi.fn(() => "blob:mock-audio"),
      revokeObjectURL: vi.fn(),
    });
    vi.stubGlobal(
      "Audio",
      class MockAudio {
        playbackRate = 1;
        currentTime = 0;
        onended: (() => void) | null = null;
        onerror: (() => void) | null = null;
        pause() {}
        async play() {
          throw new DOMException("play() failed because user didn't interact", "NotAllowedError");
        }
      }
    );

    await act(async () => {
      root.render(
        <SessionProvider>
          <AudioPlayer text="Tap Play check" locale="en-IN" autoPlay />
        </SessionProvider>
      );
      await new Promise((r) => setTimeout(r, 40));
    });

    expect(container.textContent).toContain("Tap Play above to listen");
    expect(container.textContent).toContain("Resume");
  });
});
