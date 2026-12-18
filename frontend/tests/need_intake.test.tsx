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

describe("Stage 1 /need Need Identification Page", () => {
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

  it("renders 5 domains, discovers reviewed schemes, hides DRAFT items, persists to Firestore session, and navigates to /eligibility", async () => {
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
      if (url.endsWith("/api/v1/discovery/search") && method === "POST") {
        return jsonResp({
          session_id: "sess_need_001",
          locale: "en-IN",
          intent: {
            normalized_query: "I need a Maharashtra college tuition fee scholarship for students",
            detected_language: "en-IN",
            primary_domain: "education",
            candidate_domains: ["education"],
            assistance_required: "tuition_fee_scholarship",
            beneficiary_type: "student",
            state_code: "MH",
            keywords: ["Maharashtra", "scholarship", "college"],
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
            missing_context: ["annual_family_income"],
            ambiguous: false,
            clarifying_prompt: null,
            provider_used: "sarvam",
            model_used: "sarvam-105b",
          },
          // Deliberately include an unexpected DRAFT item to verify frontend review-gate defense
          candidates: [WORKFLOW_READY_CANDIDATE, UNEXPECTED_DRAFT_ITEM],
          total_matched: 2,
          catalogue_empty: false,
          no_match: false,
          fallback_used: false,
          notice: null,
          disclaimer: "Preliminary discovery match only — never an official eligibility approval.",
        });
      }
      return jsonResp({}, 404);
    });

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

    // Verify localized prompt & all 5 domain cards appear
    expect(container.textContent).toContain("What is your problem today?");
    expect(container.textContent).toContain("Social Welfare & Pensions");
    expect(container.textContent).toContain("Energy, Rooftop Solar & EV");
    expect(container.textContent).toContain("Finance, Credit & Insurance");
    expect(container.textContent).toContain("Education & Scholarships");
    expect(container.textContent).toContain("Women Empowerment & Maternity");

    // Eligibility button locked prior to search
    const lockedBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Eligibility Check Locked")
    );
    expect(lockedBtn?.disabled).toBe(true);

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

    // Verify authenticated headers sent to POST /api/v1/discovery/search
    const searchCall = fetchSpy.mock.calls.find(([u]) =>
      String(u).includes("/api/v1/discovery/search")
    );
    expect(searchCall).toBeTruthy();
    const searchHeaders = searchCall?.[1]?.headers as Record<string, string>;
    expect(searchHeaders.Authorization).toBe("Bearer mock-guest-token");
    expect(searchHeaders["X-Session-Id"]).toBe("sess_need_001");

    // Verify SchemeCard renders reviewed WORKFLOW_READY scheme and hides DRAFT
    expect(container.textContent).toContain("Rajarshi Shahu Tuition Fee Scholarship");
    expect(container.textContent).toContain("WORKFLOW READY");
    expect(container.textContent).toContain("Directorate of Higher Education, Maharashtra");
    expect(container.textContent).not.toContain("Unreviewed Draft Scheme Should Never Appear");

    // Verify inferred personal facts stay strictly unconfirmed
    expect(container.textContent).toContain("UNCONFIRMED — VERIFY AT STAGE 2");
    expect(container.textContent).toContain("residency_state: MH");

    // Verify Firestore session PATCH persisted confirmed requirements & candidate scheme IDs
    expect(sessionState.confirmed_domain_id).toBe("education");
    expect(sessionState.candidate_scheme_ids).toEqual(["edu_mh_reviewed_shahu"]);
    expect(sessionState.confirmed_facts_count).toBe(0);

    // Synthesized speech auto-played when voice_output_enabled=true
    expect(
      fetchSpy.mock.calls.some(([u]) => String(u).includes("/api/v1/speech/synthesize"))
    ).toBe(true);

    // Proceed to /eligibility unlocks & preserves session context
    const proceedBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Proceed to Eligibility Assessment")
    );
    expect(proceedBtn).toBeTruthy();
    expect(proceedBtn?.disabled).toBe(false);

    await act(async () => {
      proceedBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });
    expect(container.textContent).toContain("Stage 2");
    expect(sessionState.active_stage).toBe("eligibility");
    expect(sessionState.selected_scheme_id).toBe("edu_mh_reviewed_shahu");
  });

  it("handles voice input transcript, ambiguous clarification, empty catalogue, and API error retries cleanly across Marathi/Hindi", async () => {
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
      if (url.endsWith("/api/v1/discovery/search") && method === "POST") {
        callNum += 1;
        if (callNum === 1) {
          return jsonResp({ detail: "Too many discovery requests." }, 429, { "Retry-After": "12" });
        }
        if (callNum === 2) {
          return jsonResp({
            session_id: "sess_need_001",
            locale: "mr-IN",
            intent: {
              normalized_query: "मदत हवी",
              detected_language: "mr-IN",
              primary_domain: null,
              candidate_domains: [],
              assistance_required: null,
              beneficiary_type: null,
              state_code: null,
              keywords: ["मदत"],
              inferred_facts: [],
              missing_context: ["residency_state", "primary_domain"],
              ambiguous: true,
              clarifying_prompt: "कृपया तुमची गरज थोडी अधिक स्पष्ट करा.",
              provider_used: "rule_fallback",
              model_used: null,
            },
            candidates: [],
            total_matched: 0,
            catalogue_empty: true,
            no_match: true,
            fallback_used: true,
            notice: "अद्याप पडताळलेल्या योजना आयात केलेल्या नाहीत.",
            disclaimer: "प्राथमिक माहिती.",
          });
        }
        return jsonResp({
          session_id: "sess_need_001",
          locale: "mr-IN",
          intent: {
            normalized_query: "आधीची जतन गरज मदत हवी",
            detected_language: "mr-IN",
            primary_domain: "social_welfare",
            candidate_domains: ["social_welfare"],
            assistance_required: "social_welfare",
            beneficiary_type: null,
            state_code: null,
            keywords: ["मदत"],
            inferred_facts: [],
            missing_context: [],
            ambiguous: false,
            clarifying_prompt: null,
            provider_used: "rule_fallback",
            model_used: null,
          },
          candidates: [],
          total_matched: 0,
          catalogue_empty: false,
          no_match: true,
          fallback_used: false,
          notice: "जुळणारी पडताळणीकृत योजना आढळली नाही.",
          disclaimer: "प्राथमिक माहिती.",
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

    // Resumed Marathi session banner displays restored confirmed query & candidate count
    expect(container.textContent).toContain("मागील सत्रातील गरज जतन आहे");
    expect(container.textContent).toContain("सामाजिक कल्याण व निवृत्तीवेतन");

    // 1. Trigger API error (429) using Refresh Candidates button & test Retry
    const refreshBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("जतन गरजेसाठी योजना पुन्हा लोड करा")
    );
    await act(async () => {
      refreshBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("12");

    const retryBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("पुन्हा शोधा")
    );
    expect(retryBtn).toBeTruthy();

    await act(async () => {
      retryBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    // 2. Verify ambiguous clarification + empty catalogue + fallback notice rendered without fabricated schemes
    expect(container.textContent).toContain("कृपया तुमची गरज थोडी अधिक स्पष्ट करा.");
    expect(container.textContent).toContain("अद्याप पडताळलेल्या योजना प्रकाशित नाहीत");
    expect(container.textContent).toContain("rule_fallback");

    // 3. Voice recording -> editable transcript -> submit -> no-match state
    const speakBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("बोलून नोंदवा")
    );
    expect(speakBtn).toBeTruthy();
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
    expect(useTranscriptBtn).toBeTruthy();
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

    // 4. Switch to Hindi cleanly mid-page
    const hindiBtn = Array.from(container.querySelectorAll("button")).find(
      (btn) => btn.textContent?.trim() === "हिन्दी"
    );
    await act(async () => {
      hindiBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("आज आपकी समस्या या आवश्यकता क्या है?");
  });
});
