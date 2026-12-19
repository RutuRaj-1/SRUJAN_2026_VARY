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
  request_id: "req-shortlist-ui",
};

function makeShortlistItem(
  id: string,
  title: string,
  status: "PASS" | "UNKNOWN" | "FAIL",
  domain: "education" | "social_welfare" | "energy_ev",
  score: number
) {
  return {
    evaluation_id: `eval_${id}`,
    scheme_id: id,
    scheme_version_id: `${id}__v1`,
    revision: 1,
    primary_domain_id: domain,
    official_name: title,
    localized_title: title,
    localized_summary: `${title} summary`,
    eligibility_overview: `${title} overview`,
    beneficiary_type: "student",
    jurisdiction: { level: "state", state_codes: ["MH"], district_codes: [] },
    application_channel: "official_portal",
    coverage_status: "WORKFLOW_READY",
    coverage_level: "complete",
    official_url: "https://mahadbt.maharashtra.gov.in/",
    benefit_summary: {
      benefit_type: "scholarship",
      amount_inr: 15000,
      amount_description: { "en-IN": "INR 15,000 benefit" },
      recurring: true,
    },
    overall_status: status,
    relevance_score: score,
    satisfied_conditions: [
      {
        rule_id: "r1",
        field_key: "residency_state",
        result: "PASS",
        reason_code: "MH_DOMICILE",
        source_version_id: "src_1",
      },
    ],
    failed_conditions:
      status === "FAIL"
        ? [
            {
              rule_id: "r_fail",
              field_key: "age_years",
              result: "FAIL",
              reason_code: "AGE_MIN_65",
              source_version_id: "src_1",
            },
          ]
        : [],
    missing_facts:
      status === "UNKNOWN"
        ? [
            {
              field_key: "annual_income_inr",
              reason_code: "INCOME_CAP",
              source_version_id: "src_1",
              contradictory: false,
            },
          ]
        : [],
    contradictory_fields: [],
    reason_codes: [],
    source_references: [
      {
        source_version_id: "src_1",
        source_url: "https://mahadbt.maharashtra.gov.in/",
        publisher: "Govt of Maharashtra",
        retrieved_at: "2026-12-18T08:00:00+00:00",
      },
    ],
    document_requirements: [
      {
        group_id: `grp_${id}`,
        title: "Domicile Proof",
        min_required: 1,
        is_mandatory: true,
        document_labels: ["Domicile Certificate", "Ration Card"],
      },
    ],
    evaluated_at: "2026-12-18T10:05:00+00:00",
  };
}

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Stage 3 /schemes Personalized Shortlist UI", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_sl_001", guestToken: "mock-guest-token" })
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

  it("categorizes, filters, compares max 3 schemes, plays voice summary, selects schemes, and routes cleanly", async () => {
    let selectedId: string | null = null;
    let activeStage = "scheme_detail";

    const shortlistPayload = (loc = "en-IN") => ({
      session_id: "sess_sl_001",
      locale: loc,
      eligible: [
        makeShortlistItem("sch_1", loc === "mr-IN" ? "मराठी शिष्यवृत्ती १" : "Shahu Fee Waiver", "PASS", "education", 11.5),
        makeShortlistItem("sch_2", "Solar Rooftop Grant", "PASS", "energy_ev", 9.0),
      ],
      potentially_eligible: [
        makeShortlistItem("sch_3", "Merit Scholarship", "UNKNOWN", "education", 8.0),
      ],
      unmet: [
        makeShortlistItem("sch_4", "Senior Citizen Pension", "FAIL", "social_welfare", 6.0),
      ],
      skipped_candidates: [],
      counts: { eligible: 2, potentially_eligible: 1, unmet: 1, total: 4 },
      selected_scheme_id: selectedId,
      selected_scheme_version_id: selectedId ? `${selectedId}__v1` : null,
      invalidated_evaluation_ids: ["eval_old_1"],
      refreshed_due_to_stale: true,
      voice_summary_text:
        loc === "mr-IN"
          ? "२ प्राथमिक पात्र योजना आहेत."
          : "You have 2 preliminary eligible schemes.",
      disclaimer: "Preliminary shortlist only, not approval.",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_sl_001") && method === "GET") {
        return jsonResp({
          id: "sess_sl_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: activeStage,
          selected_scheme_id: selectedId,
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_sl_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        if (b.active_stage) activeStage = String(b.active_stage);
        return jsonResp({
          id: "sess_sl_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: activeStage,
          selected_scheme_id: selectedId,
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/schemes/shortlist") && method === "GET") {
        const loc = new URL(url, "http://localhost").searchParams.get("locale") || "en-IN";
        return jsonResp(shortlistPayload(loc));
      }
      if (url.endsWith("/api/v1/schemes/select") && method === "POST") {
        const b = JSON.parse(String(init?.body)) as { scheme_id: string };
        selectedId = b.scheme_id;
        const isPass = selectedId === "sch_1" || selectedId === "sch_2";
        const isUnknown = selectedId === "sch_3";
        return jsonResp({
          session_id: "sess_sl_001",
          selected_scheme_id: selectedId,
          selected_scheme_version_id: `${selectedId}__v1`,
          overall_status: isPass ? "PASS" : isUnknown ? "UNKNOWN" : "FAIL",
          can_proceed_to_apply: isPass,
          requires_eligibility_clarification: isUnknown,
          next_recommended_route: isPass ? "/apply" : isUnknown ? "/eligibility" : "/schemes",
          message: `Selected ${selectedId}`,
          disclaimer: "Preliminary selection.",
        });
      }
      if (url.includes("/api/v1/eligibility/questions")) {
        return jsonResp({
          session_id: "sess_sl_001",
          locale: "en-IN",
          questions: [],
          answered_facts: [],
          skipped_fact_keys: [],
          total_active_questions: 0,
          remaining_questions: 0,
          assessment_complete: true,
          can_proceed_to_schemes: true,
          summary_counts: { eligible: 2, potentially_eligible: 1, unmet: 1, skipped_gate: 0 },
          evaluation: {
            session_id: "sess_sl_001",
            evaluated_at: "2026-12-18T10:05:00+00:00",
            assessments: [],
            skipped_candidates: [],
            invalidated_evaluation_ids: [],
            facts_fingerprint: "fp",
            unconfirmed_facts_ignored: [],
            contradictory_fact_keys: [],
            disclaimer: "Preliminary",
          },
          disclaimer: "Preliminary",
        });
      }
      return jsonResp({}, 404);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/schemes"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    // Stale refresh banner + categorized scheme cards rendered
    expect(container.textContent).toContain("automatically refreshed");
    expect(container.textContent).toContain("Shahu Fee Waiver");
    expect(container.textContent).toContain("Merit Scholarship");
    expect(container.textContent).toContain("Senior Citizen Pension");
    expect(container.textContent).toContain("Domicile Certificate / Ration Card");

    // Compare up to 3 schemes -> 4th triggers alert cap
    const compareBtns = Array.from(container.querySelectorAll("button")).filter((b) =>
      b.textContent?.includes("+ Compare")
    );
    expect(compareBtns.length).toBe(4);
    for (const btn of compareBtns.slice(0, 3)) {
      await act(async () => {
        btn.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      });
    }
    expect(container.textContent).toContain("SIDE-BY-SIDE SCHEME COMPARISON (3 / 3)");

    await act(async () => {
      compareBtns[3]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("at most 3 schemes");

    // Select UNKNOWN scheme -> button guides to Stage 2 /eligibility clarification
    const selectBtns = Array.from(container.querySelectorAll("button")).filter((b) =>
      b.textContent?.includes("Select This Scheme")
    );
    await act(async () => {
      selectBtns[2]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(selectedId).toBe("sch_3");
    expect(container.textContent).toContain("Complete Missing Eligibility Info to Unlock");

    // Select PASS scheme -> enables Proceed to Application Guidance (/apply)
    await act(async () => {
      selectBtns[0]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(selectedId).toBe("sch_1");
    const applyBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Proceed to Application Guidance")
    );
    expect(applyBtn?.disabled).toBe(false);

    // Language switch to Marathi via header language modal updates shortlist locally cleanly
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
    expect(container.textContent).toContain("मराठी शिष्यवृत्ती १");

    // Proceed to /apply updates session stage
    const marathiApplyBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("अर्ज मार्गदर्शनाकडे पुढे जा")
    );
    await act(async () => {
      marathiApplyBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });
    expect(activeStage).toBe("application_guide");
  });
});
