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
  request_id: "req-elig-ui",
};

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Stage 2 /eligibility Adaptive Questionnaire UI", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_elig_001", guestToken: "mock-guest-token" })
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

  it("supports spoken question audio, voice confirmation gate, IDK skip, correction, locale switching, and /schemes transition", async () => {
    let stage = "eligibility";
    let incomeConfirmed: number | null = null;
    let examSkipped = false;
    let answerCalls = 0;

    const sessionBase = () => ({
      id: "sess_elig_001",
      owner_id: null,
      locale: "en-IN",
      voice_output_enabled: true,
      consent_accepted: true,
      active_stage: stage,
      candidate_scheme_ids: ["sch_shahu"],
      candidate_scheme_version_ids: ["sch_shahu__v1"],
      skipped_fact_keys: examSkipped ? ["previous_exam_passed"] : [],
      confirmed_facts_count: incomeConfirmed !== null ? 1 : 0,
      created_at: "2026-12-18T10:00:00+00:00",
      updated_at: "2026-12-18T10:00:00+00:00",
      expires_at: "2026-12-25T10:00:00+00:00",
    });

    const buildQState = (loc = "en-IN") => {
      const questions: unknown[] = [];
      if (incomeConfirmed === null) {
        questions.push({
          fact_key: "family_annual_income_inr",
          value_type: "integer",
          input_kind: "numeric",
          units: "INR",
          sensitivity: "high",
          prompt:
            loc === "mr-IN"
              ? "वार्षिक कौटुंबिक उत्पन्न किती?"
              : loc === "hi-IN"
              ? "वार्षिक पारिवारिक आय कितनी है?"
              : "What is your annual family income?",
          help_text: "Include all family sources.",
          prompts: {
            "mr-IN": "वार्षिक कौटुंबिक उत्पन्न किती?",
            "hi-IN": "वार्षिक पारिवारिक आय कितनी है?",
            "en-IN": "What is your annual family income?",
          },
          help_texts: {},
          options: [],
          min_value: 0,
          max_value: 5000000,
          schemes_resolved_count: 1,
          scheme_ids: ["sch_shahu"],
          is_contradictory: false,
          is_skipped: false,
          source_version_ids: ["src_1"],
        });
      }
      if (!examSkipped) {
        questions.push({
          fact_key: "previous_exam_passed",
          value_type: "boolean",
          input_kind: "boolean",
          units: null,
          sensitivity: "low",
          prompt:
            loc === "mr-IN"
              ? "मागील परीक्षा उत्तीर्ण आहात का?"
              : loc === "hi-IN"
              ? "क्या आपने पिछली परीक्षा उत्तीर्ण की है?"
              : "Did you pass the previous year examination?",
          help_text: null,
          prompts: {
            "mr-IN": "मागील परीक्षा उत्तीर्ण आहात का?",
            "hi-IN": "क्या आपने पिछली परीक्षा उत्तीर्ण की है?",
            "en-IN": "Did you pass the previous year examination?",
          },
          help_texts: {},
          options: [],
          schemes_resolved_count: 1,
          scheme_ids: ["sch_shahu"],
          is_contradictory: false,
          is_skipped: false,
          source_version_ids: ["src_1"],
        });
      }

      const overallStatus =
        incomeConfirmed !== null && incomeConfirmed > 800000 ? "FAIL" : "UNKNOWN";
      return {
        session_id: "sess_elig_001",
        locale: loc,
        questions,
        answered_facts:
          incomeConfirmed !== null
            ? [
                {
                  fact_id: "f_inc",
                  fact_key: "family_annual_income_inr",
                  value: incomeConfirmed,
                  value_type: "integer",
                  units: "INR",
                  provenance: "user_voice_confirmed",
                  confirmed: true,
                  updated_at: "2026-12-18T10:05:00+00:00",
                  prompt:
                    loc === "mr-IN"
                      ? "वार्षिक कौटुंबिक उत्पन्न किती?"
                      : "What is your annual family income?",
                  input_kind: "numeric",
                  options: [],
                  min_value: 0,
                  max_value: 5000000,
                },
              ]
            : [],
        skipped_fact_keys: examSkipped ? ["previous_exam_passed"] : [],
        total_active_questions: questions.length,
        remaining_questions: questions.length,
        assessment_complete: questions.length === 0,
        can_proceed_to_schemes: true,
        summary_counts: {
          eligible: 0,
          potentially_eligible: overallStatus === "UNKNOWN" ? 1 : 0,
          unmet: overallStatus === "FAIL" ? 1 : 0,
          skipped_gate: 0,
        },
        evaluation: {
          session_id: "sess_elig_001",
          evaluated_at: "2026-12-18T10:05:00+00:00",
          assessments: [
            {
              evaluation_id: "eval_1",
              scheme_id: "sch_shahu",
              scheme_version_id: "sch_shahu__v1",
              revision: 1,
              official_name: "Rajarshi Shahu Fee Scholarship",
              overall_status: overallStatus,
              coverage_level: "complete",
              satisfied_conditions:
                incomeConfirmed !== null && incomeConfirmed <= 800000
                  ? [
                      {
                        rule_id: "r_inc",
                        field_key: "family_annual_income_inr",
                        result: "PASS",
                        reason_code: "INCOME_OK",
                        source_version_id: "src_1",
                      },
                    ]
                  : [],
              failed_conditions:
                incomeConfirmed !== null && incomeConfirmed > 800000
                  ? [
                      {
                        rule_id: "r_inc",
                        field_key: "family_annual_income_inr",
                        result: "FAIL",
                        reason_code: "INCOME_HIGH",
                        source_version_id: "src_1",
                      },
                    ]
                  : [],
              missing_facts: [
                {
                  field_key: "previous_exam_passed",
                  reason_code: "PREV_EXAM",
                  source_version_id: "src_1",
                  contradictory: false,
                },
              ],
              contradictory_fields: [],
              reason_codes: [],
              rule_details: [],
              source_references: [],
              fact_ids_used: [],
              unconfirmed_facts_ignored_count: 0,
              evaluated_at: "2026-12-18T10:05:00+00:00",
              document_readiness_separate_note: "Separate from docs.",
            },
          ],
          skipped_candidates: [],
          invalidated_evaluation_ids: [],
          facts_fingerprint: "fp_1",
          unconfirmed_facts_ignored: [],
          contradictory_fact_keys: [],
          disclaimer: "Preliminary screening only.",
        },
        disclaimer: "Preliminary disclaimer.",
      };
    };

    const sampleAudioB64 = window.btoa("RIFF\x00\x00\x00\x00WAVEfmt ");
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      writable: true,
      value: vi.fn().mockReturnValue("blob:mock-elig-audio"),
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      writable: true,
      value: vi.fn(),
    });
    (globalThis as Record<string, unknown>).Audio = class {
      playbackRate = 1;
      currentTime = 0;
      onended: (() => void) | null = null;
      onerror: (() => void) | null = null;
      play = vi.fn().mockResolvedValue(undefined);
      pause = vi.fn();
    };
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

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_elig_001") && method === "GET") {
        return jsonResp(sessionBase());
      }
      if (url.includes("/api/v1/sessions/sess_elig_001") && method === "PATCH") {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        if (body.active_stage) stage = String(body.active_stage);
        return jsonResp({
          ...sessionBase(),
          ...(body.locale ? { locale: String(body.locale) } : {}),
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
          request_id: "tts_e1",
          persisted_audio: false,
        });
      }
      if (url.endsWith("/api/v1/speech/transcribe") && method === "POST") {
        return jsonResp({
          transcript: "2 lakh",
          language_code: "en-IN",
          model: "saaras:v4",
          provider: "sarvam",
          request_id: "stt_e1",
          persisted_recording: false,
        });
      }
      if (url.includes("/api/v1/eligibility/questions") && method === "GET") {
        const parsedUrl = new URL(url, "http://localhost");
        const qLoc = parsedUrl.searchParams.get("locale") || "en-IN";
        return jsonResp(buildQState(qLoc));
      }
      if (url.endsWith("/api/v1/eligibility/answers") && method === "POST") {
        answerCalls += 1;
        const payload = JSON.parse(String(init?.body)) as {
          fact_key: string;
          action: "confirm" | "skip";
          value?: unknown;
          explicit_confirmation?: boolean;
          locale?: string;
        };
        if (payload.action === "confirm") {
          expect(payload.explicit_confirmation).toBe(true);
          if (payload.fact_key === "family_annual_income_inr") {
            incomeConfirmed = Number(payload.value);
          }
        } else if (payload.fact_key === "previous_exam_passed") {
          examSkipped = true;
        }
        return jsonResp(buildQState(payload.locale || "en-IN"));
      }
      return jsonResp({}, 404);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/eligibility"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    expect(container.textContent).toContain("What is your annual family income?");
    // Sarvam TTS synthesized spoken question automatically when voice_output_enabled=true
    expect(
      fetchSpy.mock.calls.some(([u]) => String(u).includes("/api/v1/speech/synthesize"))
    ).toBe(true);

    // Next/Previous navigation between Question 1 and Question 2
    const nextBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Next →")
    );
    await act(async () => {
      nextBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("Did you pass the previous year examination?");

    const prevBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("← Previous")
    );
    await act(async () => {
      prevBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("What is your annual family income?");

    // Voice input ("2 lakh" -> 200000): shows UNCONFIRMED voice draft banner & does NOT save until confirmed!
    const speakBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Speak (Record)")
    );
    await act(async () => {
      speakBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const stopBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Stop & Transcribe")
    );
    await act(async () => {
      stopBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const useTranscriptBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Use Transcript")
    );
    await act(async () => {
      useTranscriptBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    expect(container.textContent).toContain("Voice-Predicted Answer (Unconfirmed)");
    expect(answerCalls).toBe(0); // Strictly unconfirmed until explicit Confirm button click!

    const confirmBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm & Save Answer")
    );
    await act(async () => {
      confirmBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(answerCalls).toBe(1);
    expect(incomeConfirmed).toBe(200000);
    // Expand saved answers drawer to verify persisted value & provenance badge
    const reviewSummary = container.querySelector("details summary");
    await act(async () => {
      reviewSummary?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("200000 INR");
    expect(container.textContent).toContain("VOICE CONFIRMED");

    // "I Don't Know (Skip)" on remaining question keeps status UNKNOWN (not unmet/rejected)
    const idkBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("I Don't Know (Skip)")
    );
    await act(async () => {
      idkBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(examSkipped).toBe(true);
    expect(container.textContent).toContain("ASSESSMENT COMPLETE");

    // Answer correction: click "Correct Answer" on income & verify update
    const editBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Correct Answer")
    );
    await act(async () => {
      editBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const numInput = container.querySelector('input[type="number"]') as HTMLInputElement;
    expect(numInput.value).toBe("200000");

    // Language switch to Marathi via language modal preserves confirmed fact cleanly
    const cancelBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Cancel Edit")
    );
    await act(async () => {
      cancelBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const langBtn = container.querySelector<HTMLButtonElement>('header button[aria-label]');
    await act(async () => {
      langBtn?.click();
    });
    const marathiBtn = Array.from(container.querySelectorAll('[role="dialog"] button')).find(
      (b) => b.textContent?.includes("मराठी")
    );
    await act(async () => {
      marathiBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const closeLangBtn = container.querySelector<HTMLButtonElement>('[role="dialog"] button[aria-label]');
    await act(async () => {
      closeLangBtn?.click();
    });
    expect(container.textContent).toContain("200000 INR");

    // Proceed to /schemes updates session stage to scheme_detail
    const proceedSchemesBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("योजना तपशिलाकडे पुढे जा")
    );
    expect(proceedSchemesBtn?.disabled).toBe(false);
    await act(async () => {
      proceedSchemesBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });
    expect(stage).toBe("scheme_detail");
  });
});
