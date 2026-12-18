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
    gemini_configured: true,
  },
  timestamp_utc: "2026-12-18T10:00:00+00:00",
  request_id: "req-need-test",
};

const WORKFLOW_READY_CANDIDATE = {
  scheme_id: "edu_mh_reviewed_shahu",
  canonical_slug: "rajarshi-shahu-tuition-fee-scholarship",
  scheme_version_id: "edu_mh_reviewed_shahu__v1",
  revision: 1,
  primary_domain_id: "education",
  official_name: "Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti Scheme",
  localized_title: "Rajarshi Shahu Tuition Fee Scholarship",
  localized_summary: "100% or 50% tuition & exam fee reimbursement for EBC students in CAP courses.",
  beneficiary_type: "student",
  jurisdiction: { level: "state", state_codes: ["MH"], district_codes: [] },
  application_channel: "official_portal",
  coverage_status: "WORKFLOW_READY",
  coverage_level: "complete",
  official_url: "https://mahadbt.maharashtra.gov.in/",
  benefit_summary: {
    benefit_type: "scholarship",
    amount_inr: 25000,
    amount_description: {
      "en-IN": "Tuition and exam fee reimbursement up to verified CAP fee ceiling.",
      "mr-IN": "CAP अभ्यासक्रमांसाठी शिक्षण व परीक्षा शुल्क प्रतिपूर्ती.",
      "hi-IN": "CAP पाठ्यक्रमों के लिए शिक्षण एवं परीक्षा शुल्क प्रतिपूर्ति।",
    },
    recurring: true,
  },
  source_references: [
    {
      source_version_id: "src_mahadbt_shahu__v1",
      source_url: "https://mahadbt.maharashtra.gov.in/",
      publisher: "Directorate of Higher Education, Maharashtra",
      retrieved_at: "2026-12-18T08:00:00+00:00",
    },
  ],
  match_score: 11.5,
  match_reasons: ["Primary domain match (education)", "Applicable to Maharashtra (MH)"],
};

const UNEXPECTED_DRAFT_ITEM = {
  ...WORKFLOW_READY_CANDIDATE,
  scheme_id: "draft_must_stay_hidden",
  scheme_version_id: "draft_must_stay_hidden__v1",
  localized_title: "Unreviewed Draft Scheme Should Never Appear",
  official_name: "Unreviewed Draft Scheme Should Never Appear",
  coverage_status: "DRAFT",
};

function jsonResp(payload: unknown, status = 200, headers?: Record<string, string>): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json", ...(headers ?? {}) },
  });
}

describe("Unified / and /need Voice-First Workspace & Persisted Discovery", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.sessionStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_need_001", guestToken: "mock-guest-token" })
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

  it("renders unified workspace + 5 explanatory sections, discovers schemes inline, hides DRAFT, persists history, and navigates to /eligibility", async () => {
    let sessionState: Record<string, unknown> = {
      id: "sess_need_001",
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

    const sampleAudioB64 = window.btoa("RIFF\x00\x00\x00\x00WAVEfmt ");
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      writable: true,
      value: vi.fn().mockReturnValue("blob:mock-tts"),
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      writable: true,
      value: vi.fn(),
    });
    const playSpy = vi.fn().mockResolvedValue(undefined);
    (globalThis as Record<string, unknown>).Audio = class {
      playbackRate = 1;
      currentTime = 0;
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = playSpy;
      pause = vi.fn();
    };

    const persistedTurns: Array<Record<string, unknown>> = [];

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_need_001") && method === "GET") {
        return jsonResp(sessionState);
      }
      if (url.includes("/api/v1/sessions/sess_need_001") && method === "PATCH") {
        const patchBody = JSON.parse(String(init?.body)) as Record<string, unknown>;
        sessionState = { ...sessionState, ...patchBody };
        return jsonResp(sessionState);
      }
      if (url.includes("/api/v1/conversation/history") && method === "GET") {
        return jsonResp({
          session_id: "sess_need_001",
          turns: persistedTurns,
          total_count: persistedTurns.length,
          max_persisted_turns: 40,
        });
      }
      if (url.endsWith("/api/v1/speech/synthesize") && method === "POST") {
        return jsonResp({
          audio_base64: sampleAudioB64,
          mime_type: "audio/wav",
          language_code: "en-IN",
          model: "bulbul:v4-flash",
          speaker: "simran_en_customer",
          provider: "sarvam",
          request_id: "tts_need_1",
          persisted_audio: false,
        });
      }
      if (url.endsWith("/api/v1/conversation/message") && method === "POST") {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        const responsePayload = {
          session_id: "sess_need_001",
          stage: "need_intake",
          locale: "en-IN",
          reply_text:
            "Found verified scheme: Rajarshi Shahu Tuition Fee Scholarship. Proceed to check your eligibility.",
          source_references: WORKFLOW_READY_CANDIDATE.source_references,
          suggested_actions: [],
          clarifying_questions: ["Is your family annual income below ₹8,00,000?"],
          navigation_recommendation: {
            route: "/eligibility",
            stage: "eligibility",
            label: "Check Eligibility",
            reason: "Proceed to verify criteria.",
          },
          refusal_reason: null,
          provider_used: "sarvam",
          model_used: "sarvam-105b",
          fallback_used: false,
          grounded: true,
          disclaimer: "Preliminary discovery match only — never an official eligibility approval.",
          client_message_id: String(body.client_message_id ?? "m1"),
          idempotent_replay: false,
          // Deliberately inject DRAFT item to verify fail-closed frontend defense
          discovery_candidates: [WORKFLOW_READY_CANDIDATE, UNEXPECTED_DRAFT_ITEM],
          discovery_ambiguous: false,
          discovery_no_match: false,
          discovery_catalogue_empty: false,
          discovery_disclaimer: "Preliminary discovery match only.",
          inferred_facts: [
            {
              fact_key: "residency_state",
              value: "MH",
              value_type: "string",
              confidence: 0.9,
              confirmed: false,
              needs_explicit_confirmation: true,
              source_phrase: "Maharashtra",
            },
          ],
        };
        persistedTurns.push(
          {
            id: "t_u_1",
            role: "citizen",
            stage: "need_intake",
            locale: "en-IN",
            input_mode: "text",
            text: String(body.message),
            source_references: [],
            suggested_actions: [],
            clarifying_questions: [],
            discovery_candidates: [],
            discovery_ambiguous: false,
            discovery_no_match: false,
            discovery_catalogue_empty: false,
            inferred_facts: [],
            fallback_used: false,
            created_at: "2026-12-18T10:00:05+00:00",
          },
          {
            id: "t_a_1",
            role: "assistant",
            stage: "need_intake",
            locale: "en-IN",
            input_mode: "text",
            text: responsePayload.reply_text,
            provider_used: "sarvam",
            fallback_used: false,
            source_references: WORKFLOW_READY_CANDIDATE.source_references,
            suggested_actions: [],
            clarifying_questions: responsePayload.clarifying_questions,
            navigation_recommendation: responsePayload.navigation_recommendation,
            discovery_candidates: [WORKFLOW_READY_CANDIDATE],
            discovery_ambiguous: false,
            discovery_no_match: false,
            discovery_catalogue_empty: false,
            inferred_facts: responsePayload.inferred_facts,
            created_at: "2026-12-18T10:00:06+00:00",
          }
        );
        return jsonResp(responsePayload);
      }
      return jsonResp({}, 404);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    // Verify welcome prompt + all 5 domain cards + explanatory sections below workspace
    expect(container.textContent).toContain("What is your problem today?");
    expect(container.textContent).toContain("About JANSETU AI");
    expect(container.textContent).toContain("7-Step Citizen Guidance Process");
    expect(container.textContent).toContain("Voice Accessibility in 7 Languages");
    expect(container.textContent).toContain("Privacy & Safety Practices");
    expect(container.textContent).toContain("Social Welfare & Pensions");
    expect(container.textContent).toContain("Education & Scholarships");

    // Click "Try Example Query" for Education domain (4th example button)
    const exampleBtns = Array.from(container.querySelectorAll("button")).filter((b) =>
      b.textContent?.includes("Try Example Query")
    );
    expect(exampleBtns.length).toBe(5);
    await act(async () => {
      exampleBtns[3]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    const submitBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Find Matching Schemes")
    );
    await act(async () => {
      submitBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    // Verify authenticated headers & idempotency sent to POST /api/v1/conversation/message
    const msgCall = fetchSpy.mock.calls.find(([u]) =>
      String(u).includes("/api/v1/conversation/message")
    );
    expect(msgCall).toBeTruthy();
    const msgHeaders = msgCall?.[1]?.headers as Record<string, string>;
    expect(msgHeaders.Authorization).toBe("Bearer mock-guest-token");
    expect(msgHeaders["X-Session-Id"]).toBe("sess_need_001");
    expect(msgHeaders["Idempotency-Key"]).toBeTruthy();

    // Verify SchemeCard renders reviewed WORKFLOW_READY scheme INSIDE conversation & hides DRAFT
    expect(container.textContent).toContain("Rajarshi Shahu Tuition Fee Scholarship");
    expect(container.textContent).toContain("Is your family annual income below ₹8,00,000?");
    expect(container.textContent).not.toContain("Unreviewed Draft Scheme Should Never Appear");
    expect(container.textContent).toContain("residency_state: MH");

    // Verify Firestore session PATCH persisted candidate scheme IDs
    expect(sessionState.confirmed_domain_id).toBe("education");
    expect(sessionState.candidate_scheme_ids).toEqual(["edu_mh_reviewed_shahu"]);
    expect(sessionState.confirmed_facts_count).toBe(0);

    // Reload simulation -> GET /api/v1/conversation/history restores turns & cards cleanly!
    await act(async () => {
      root.unmount();
    });
    root = createRoot(container);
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
    expect(container.textContent).toContain("Rajarshi Shahu Tuition Fee Scholarship");

    // Proceed to /eligibility
    const proceedBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Proceed to Eligibility Assessment")
    );
    expect(proceedBtn).toBeTruthy();
    await act(async () => {
      proceedBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });
    expect(container.textContent).toContain("Stage 2");
    expect(sessionState.active_stage).toBe("eligibility");
  });

  it("handles resumed query fallback, voice dictation, API 429 retry with idempotency, and Marathi/Hindi switch", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "mr-IN");
    let callNum = 0;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_need_001")) {
        return jsonResp({
          id: "sess_need_001",
          owner_id: null,
          locale: "mr-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "need_intake",
          confirmed_need_query: "आधीची जतन गरज",
          confirmed_domain_id: "social_welfare",
          confirmed_state_code: "MH",
          candidate_scheme_ids: ["sw_mh_shravan_bal"],
          candidate_scheme_version_ids: ["sw_mh_shravan_bal__v1"],
          confirmed_facts_count: 0,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:00:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/conversation/history")) {
        return jsonResp({
          session_id: "sess_need_001",
          turns: [],
          total_count: 0,
          max_persisted_turns: 40,
        });
      }
      if (url.endsWith("/api/v1/speech/transcribe") && method === "POST") {
        return jsonResp({
          transcript: "मदत हवी",
          language_code: "mr-IN",
          model: "saaras:v4",
          provider: "sarvam",
          request_id: "stt_mr_1",
          persisted_recording: false,
        });
      }
      if (url.endsWith("/api/v1/conversation/message") && method === "POST") {
        callNum += 1;
        if (callNum === 1) {
          return jsonResp({ detail: "Too many discovery requests." }, 429);
        }
        if (callNum === 2) {
          return jsonResp({
            session_id: "sess_need_001",
            stage: "need_intake",
            locale: "mr-IN",
            reply_text: "अद्याप पडताळलेल्या योजना प्रकाशित नाहीत.",
            source_references: [],
            suggested_actions: [],
            clarifying_questions: ["कृपया तुमची गरज थोडी अधिक स्पष्ट करा."],
            navigation_recommendation: null,
            refusal_reason: null,
            provider_used: "grounded_fallback",
            fallback_used: true,
            grounded: true,
            disclaimer: "प्राथमिक माहिती.",
            discovery_candidates: [],
            discovery_ambiguous: true,
            discovery_no_match: true,
            discovery_catalogue_empty: true,
            inferred_facts: [],
          });
        }
        return jsonResp({
          session_id: "sess_need_001",
          stage: "need_intake",
          locale: "mr-IN",
          reply_text: "जुळणारी पडताळणीकृत योजना आढळली नाही.",
          source_references: [],
          suggested_actions: [],
          clarifying_questions: [],
          navigation_recommendation: null,
          refusal_reason: null,
          provider_used: "grounded_fallback",
          fallback_used: false,
          grounded: true,
          disclaimer: "प्राथमिक माहिती.",
          discovery_candidates: [],
          discovery_ambiguous: false,
          discovery_no_match: true,
          discovery_catalogue_empty: false,
          inferred_facts: [],
        });
      }
      return jsonResp({}, 404);
    });

    class MockRecorder {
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
        this.ondataavailable?.({ data: new Blob(["wav"], { type: "audio/webm" }) } as BlobEvent);
        this.onstop?.();
      }
    }
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop: vi.fn() }] }),
      },
    });
    (globalThis as Record<string, unknown>).MediaRecorder = MockRecorder;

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

    expect(container.textContent).toContain("मागील सत्रातील गरज जतन आहे");

    // 1. Trigger 429 & Retry cleanly
    const refreshBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("जतन गरजेसाठी योजना पुन्हा लोड करा")
    );
    await act(async () => {
      refreshBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.querySelector('[role="alert"]')?.textContent).toBeTruthy();

    const retryBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("पुन्हा शोधा")
    );
    await act(async () => {
      retryBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    expect(container.textContent).toContain("कृपया तुमची गरज थोडी अधिक स्पष्ट करा.");

    // 2. Voice dictation -> editable transcript -> submit -> no-match reply
    const speakBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("बोलून नोंदवा")
    );
    await act(async () => {
      speakBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const stopBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("थांबवा व मजकूर करा")
    );
    await act(async () => {
      stopBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const useTranscriptBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("मजकुरात वापरा")
    );
    await act(async () => {
      useTranscriptBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const submitVoiceSearchBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("योग्य योजना शोधा")
    );
    await act(async () => {
      submitVoiceSearchBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("जुळणारी पडताळणीकृत योजना आढळली नाही.");

    // 3. Switch to Hindi cleanly
    const hindiBtn = Array.from(container.querySelectorAll("header button")).find(
      (btn) => btn.textContent?.trim() === "हिन्दी"
    );
    await act(async () => {
      hindiBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("आज आपकी समस्या या आवश्यकता क्या है?");
  });
});
