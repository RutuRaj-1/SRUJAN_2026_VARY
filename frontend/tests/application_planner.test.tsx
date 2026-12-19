import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { LOCALE_STORAGE_KEY } from "../src/i18n";
import { SESSION_STORAGE_KEY } from "../src/state/SessionContext";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const MOCK_HEALTH = {
  status: "ok",
  app_env: "test",
  version: "0.1.0",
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
  request_id: "req-plan-ui",
};

describe("Stage 4 /apply Personalized Application Planner UI", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    window.localStorage.clear();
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

  it("renders roadmap, handles prereq banner, conflict recovery, Marathi toggle, and unlocks /review", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_plan_001", guestToken: "plan-token" })
    );

    let generated = false;
    let currentRevision = 1;
    let step1Status: "PENDING" | "COMPLETED_BY_USER" = "PENDING";
    let step2Status: "BLOCKED" | "PENDING" | "COMPLETED_BY_USER" = "BLOCKED";
    let triggerConflictOnce = true;

    const buildPlan = (loc: string) => {
      const mandatoryDone =
        (step1Status === "COMPLETED_BY_USER" ? 1 : 0) +
        (step2Status === "COMPLETED_BY_USER" ? 1 : 0);
      const canReview = mandatoryDone === 2;
      return {
        plan: {
          id: "plan_abc123",
          session_id: "sess_plan_001",
          owner_id: null,
          scheme_id: "sch_shahu",
          scheme_version_id: "sch_shahu__v1",
          evaluation_id: "ev_1",
          revision: currentRevision,
          stage: "application_guide",
          status: canReview ? "READY_FOR_REVIEW" : "SCREENING",
          blocked_by_task_ids: step2Status === "BLOCKED" ? ["pt_step1"] : [],
          current_task_id:
            step1Status === "PENDING"
              ? "pt_step1"
              : step2Status === "PENDING"
                ? "pt_step2"
                : null,
          readiness_percent: 100.0,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
        },
        locale: loc,
        scheme_id: "sch_shahu",
        scheme_version_id: "sch_shahu__v1",
        scheme_title:
          loc === "mr-IN" ? "राजर्षी शाहू शिक्षण शुल्क योजना" : "Rajarshi Shahu Fee Scheme",
        application_portal_url: "https://mahadbt.maharashtra.gov.in/",
        application_channel: "official_portal",
        eligibility_summary: {
          evaluation_id: "ev_1",
          overall_result: "PASS",
          missing_fields: [],
          unmet_reason_codes: [],
        },
        readiness_summary: {
          total_applicable_groups: 1,
          satisfied_groups_count: 1,
          missing_or_incomplete_groups: 0,
          readiness_percent: 100.0,
          overall_ready: true,
          note: "Groups measured cleanly.",
        },
        tasks: [
          {
            id: "pt_step1",
            plan_id: "plan_abc123",
            session_id: "sess_plan_001",
            order: 1,
            task_type: "application_step",
            source_ref_id: "step_1",
            source_version_id: "src_1",
            title: {
              "mr-IN": "कागदपत्रे तपासा",
              "hi-IN": "दस्तावेज़ जांचें",
              "en-IN": "Verify Domicile Documents",
            },
            localized_title: loc === "mr-IN" ? "कागदपत्रे तपासा" : "Verify Domicile Documents",
            status: step1Status,
            is_mandatory: true,
            depends_on_task_ids: [],
            blocker_reason: null,
            step_detail: {
              step_number: 1,
              description: "Check MahaDBT PDF proofs",
              completion_criteria: "All docs ready",
              expected_input_type: "document_check",
              official_deep_link: null,
              illustration_ref: "diag_step1_v1",
              issuing_authority: "DHE Maharashtra",
              known_timeline_text: "30 days",
              required_document_ids: ["dt_domicile"],
              required_document_labels: ["Maharashtra Domicile"],
            },
            voice_explanation: "Step 1 verify domicile.",
            source_references: [
              {
                source_version_id: "src_1",
                source_url: "https://mahadbt.maharashtra.gov.in/",
                publisher: "MahaDBT",
                retrieved_at: "2026-12-18T10:00:00+00:00",
              },
            ],
          },
          {
            id: "pt_step2",
            plan_id: "plan_abc123",
            session_id: "sess_plan_001",
            order: 2,
            task_type: "application_step",
            source_ref_id: "step_2",
            source_version_id: "src_1",
            title: {
              "mr-IN": "MahaDBT पोर्टलवर अर्ज सबमिट करा",
              "hi-IN": "MahaDBT पर आवेदन करें",
              "en-IN": "Submit Form on MahaDBT Portal",
            },
            localized_title:
              loc === "mr-IN" ? "MahaDBT पोर्टलवर अर्ज सबमिट करा" : "Submit Form on MahaDBT Portal",
            status: step2Status,
            is_mandatory: true,
            depends_on_task_ids: ["pt_step1"],
            blocker_reason:
              step2Status === "BLOCKED" ? "Complete prerequisite step(s) first: Verify Domicile Documents" : null,
            step_detail: {
              step_number: 2,
              description: "Open portal and submit online form",
              completion_criteria: "Application ID saved",
              expected_input_type: "portal_action",
              official_deep_link: "https://mahadbt.maharashtra.gov.in/",
              illustration_ref: "diag_step2_v1",
              issuing_authority: "DHE Maharashtra",
              known_timeline_text: "30 days",
              required_document_ids: [],
              required_document_labels: [],
            },
            voice_explanation: "Step 2 submit online.",
            source_references: [],
          },
        ],
        mandatory_total: 2,
        mandatory_completed: mandatoryDone,
        optional_total: 0,
        optional_completed: 0,
        unresolved_prerequisite_count: 0,
        can_proceed_to_review: canReview,
        recomputed: false,
        recompute_reasons: [],
        preserved_completed_count: 0,
        steps_published: true,
        voice_summary_text: "Your personalized MahaDBT roadmap has 2 steps.",
        disclaimer: "Informational only. Never auto-submits.",
      };
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_plan_001") && method === "GET") {
        return jsonResp({
          id: "sess_plan_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "application_guide",
          selected_scheme_id: "sch_shahu",
          selected_scheme_version_id: "sch_shahu__v1",
          confirmed_facts_count: 1,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_plan_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        return jsonResp({
          id: "sess_plan_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "application_guide",
          selected_scheme_id: "sch_shahu",
          confirmed_facts_count: 1,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/plans/current") && method === "GET") {
        if (!generated) return jsonResp({ detail: "Not found yet" }, 404);
        const loc = new URL(url, "http://localhost").searchParams.get("locale") || "en-IN";
        return jsonResp(buildPlan(loc));
      }
      if (url.endsWith("/api/v1/plans/generate") && method === "POST") {
        generated = true;
        const b = JSON.parse(String(init?.body)) as { locale?: string };
        return jsonResp(buildPlan(b.locale || "en-IN"));
      }
      if (url.includes("/api/v1/plans/plan_abc123/tasks/") && method === "PATCH") {
        if (triggerConflictOnce) {
          triggerConflictOnce = false;
          currentRevision = 2;
          return jsonResp({ detail: "Revision conflict" }, 409);
        }
        const taskId = url.split("/tasks/")[1];
        const b = JSON.parse(String(init?.body)) as { status: string; locale?: string };
        if (taskId === "pt_step1" && b.status === "COMPLETED_BY_USER") {
          step1Status = "COMPLETED_BY_USER";
          step2Status = "PENDING";
          currentRevision += 1;
        } else if (taskId === "pt_step2" && b.status === "COMPLETED_BY_USER") {
          step2Status = "COMPLETED_BY_USER";
          currentRevision += 1;
        }
        return jsonResp(buildPlan(b.locale || "en-IN"));
      }
      return jsonResp({}, 404);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/apply"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    // Verify roadmap generated, Step 1 visual guide & Step 2 blocked, /review disabled
    expect(container.textContent).toContain("0 of 2 mandatory tasks confirmed (0%)");
    expect(container.textContent).toContain("diag_step1_v1");
    expect(container.textContent).toContain("Maharashtra Domicile");

    const portalLinks = Array.from(container.querySelectorAll("a")).filter((a) =>
      a.getAttribute("href")?.includes("mahadbt.maharashtra.gov.in")
    );
    expect(portalLinks.length).toBeGreaterThan(0);
    expect(portalLinks[0]?.getAttribute("target")).toBe("_blank");
    expect(portalLinks[0]?.getAttribute("rel")).toContain("noopener");

    const reviewBtnBefore = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Proceed to Readiness Review")
    );
    expect(reviewBtnBefore?.disabled).toBe(true);

    // 1. Trigger optimistic 409 conflict -> auto reloads revision 2 cleanly
    const completeBtn1 = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm Task Complete")
    );
    await act(async () => {
      completeBtn1?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("Plan Revision #2");

    // 2. Confirm Step 1 -> unlocks Step 2
    const completeBtnAfter = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm Task Complete")
    );
    await act(async () => {
      completeBtnAfter?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("1 of 2 mandatory tasks confirmed (50%)");

    // 3. Confirm Step 2 -> unlocks /review
    const completeStep2 = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm Task Complete")
    );
    await act(async () => {
      completeStep2?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("2 of 2 mandatory tasks confirmed (100%)");
    expect(container.textContent).toContain("READY_FOR_REVIEW");

    const reviewBtnAfter = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Proceed to Readiness Review")
    );
    expect(reviewBtnAfter?.disabled).toBe(false);

    // 4. Switch locale to Marathi via header language modal -> localized labels appear cleanly
    const langBtn = container.querySelector<HTMLButtonElement>('header button[aria-label]');
    await act(async () => {
      langBtn?.click();
    });
    const mrBtn = Array.from(container.querySelectorAll('[role="dialog"] button')).find((b) =>
      b.textContent?.includes("मराठी")
    );
    await act(async () => {
      mrBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const closeLangBtn = container.querySelector<HTMLButtonElement>('[role="dialog"] button[aria-label]');
    await act(async () => {
      closeLangBtn?.click();
    });
    expect(container.textContent).toContain("राजर्षी शाहू शिक्षण शुल्क योजना");
  });
});
