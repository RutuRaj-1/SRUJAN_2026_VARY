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
  request_id: "req-review-ui",
};

describe("Stage 6 /review & Stage 7 /follow-up UI", () => {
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

  it("renders readiness dashboard, confirms submission with masking, transitions to /follow-up timeline, and reports updates", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_fin_001", guestToken: "fin-token" })
    );

    const timelineEvents = [
      {
        id: "evt_sub_1",
        plan_id: "plan_fin_1",
        session_id: "sess_fin_001",
        event_type: "SUBMISSION_REPORTED",
        status: "SUBMISSION_REPORTED",
        provenance: "user_reported",
        provenance_label: "CITIZEN-REPORTED (SELF-DECLARED)",
        is_official_verified: false,
        masked_reference: "MH2***3456",
        scheme_id: "sch_shahu",
        scheme_version_id: "sch_shahu__v1",
        recorded_at: "2026-12-18T12:00:00+00:00",
      },
    ];

    const buildStatusResp = (loc: string) => ({
      session_id: "sess_fin_001",
      locale: loc,
      scheme_id: "sch_shahu",
      scheme_version_id: "sch_shahu__v1",
      scheme_title: loc === "mr-IN" ? "राजर्षी शाहू योजना" : "Rajarshi Shahu Fee Scheme",
      plan_id: "plan_fin_1",
      plan_revision: 4,
      plan_status: timelineEvents[timelineEvents.length - 1]!.status,
      submitted_at: "2026-12-18T12:00:00+00:00",
      masked_reference: timelineEvents[timelineEvents.length - 1]!.masked_reference,
      latest_provenance: "user_reported",
      events: [...timelineEvents],
      follow_up_instructions: ["Keep receipt safe.", "Track on MahaDBT."],
      processing_timeline_text: "30-45 days",
      grievance_channels: ["DHE Helpdesk (mahadbt.maharashtra.gov.in)"],
      official_tracking_links: ["https://mahadbt.maharashtra.gov.in/"],
      source_references: [
        {
          source_version_id: "src_mahadbt_v1",
          source_url: "https://mahadbt.maharashtra.gov.in/",
          publisher: "MahaDBT",
          retrieved_at: "2026-12-18T10:00:00+00:00",
        },
      ],
      voice_summary_text: "Status summary ready.",
      disclaimer: "Citizen-reported only.",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_fin_001") && method === "GET") {
        return jsonResp({
          id: "sess_fin_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "readiness_review",
          selected_scheme_id: "sch_shahu",
          selected_scheme_version_id: "sch_shahu__v1",
          active_plan_id: "plan_fin_1",
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_fin_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        return jsonResp({
          id: "sess_fin_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: (b.active_stage as string) || "readiness_review",
          selected_scheme_id: "sch_shahu",
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/application/readiness") && method === "GET") {
        return jsonResp({
          session_id: "sess_fin_001",
          locale: "en-IN",
          readiness_category: "ready",
          reasons: ["All readiness checks satisfied."],
          issues: [],
          scheme_id: "sch_shahu",
          scheme_version_id: "sch_shahu__v1",
          scheme_title: "Rajarshi Shahu Fee Scheme",
          source_freshness: "fresh",
          source_references: [
            {
              source_version_id: "src_mahadbt_v1",
              source_url: "https://mahadbt.maharashtra.gov.in/",
              publisher: "MahaDBT",
              retrieved_at: "2026-12-18T10:00:00+00:00",
            },
          ],
          eligibility_status: "PASS",
          missing_eligibility_fields: [],
          unmet_reason_codes: [],
          document_summary: {
            total_applicable_groups: 1,
            satisfied_groups_count: 1,
            missing_or_incomplete_groups: 0,
            conditional_unconfirmed_groups: 0,
            not_applicable_groups: 0,
            readiness_percent: 100.0,
            overall_ready: true,
            separate_from_eligibility_note: "Separate from eligibility.",
          },
          document_groups: [],
          unresolved_prerequisite_count: 0,
          plan_id: "plan_fin_1",
          plan_revision: 3,
          plan_status: "READY_FOR_REVIEW",
          mandatory_tasks_completed: 2,
          mandatory_tasks_total: 2,
          completed_task_titles: ["Verify Docs", "Submit MahaDBT"],
          pending_or_blocked_task_titles: [],
          submission_instructions: {
            channel: "official_portal",
            issuing_authority: "DHE Maharashtra",
            official_url: "https://mahadbt.maharashtra.gov.in/",
            processing_timeline_text: "30-45 days",
            grievance_channels: ["DHE Helpdesk"],
            official_tracking_links: ["https://mahadbt.maharashtra.gov.in/"],
            submission_notes: [],
          },
          can_record_submission: true,
          voice_summary_text: "Ready to confirm submission.",
          disclaimer: "Informational readiness review only.",
        });
      }
      if (url.endsWith("/api/v1/application/submission") && method === "POST") {
        return jsonResp(buildStatusResp("en-IN"));
      }
      if (url.includes("/api/v1/application/status") && method === "GET") {
        const loc = new URL(url, "http://localhost").searchParams.get("locale") || "en-IN";
        return jsonResp(buildStatusResp(loc));
      }
      if (url.endsWith("/api/v1/application/status-events") && method === "POST") {
        timelineEvents.push({
          id: "evt_corr_2",
          plan_id: "plan_fin_1",
          session_id: "sess_fin_001",
          event_type: "CORRECTION_REPORTED",
          status: "CORRECTION_REPORTED",
          provenance: "user_reported",
          provenance_label: "CITIZEN-REPORTED (SELF-DECLARED)",
          is_official_verified: false,
          masked_reference: "COR***9999",
          scheme_id: "sch_shahu",
          scheme_version_id: "sch_shahu__v1",
          recorded_at: "2026-12-18T12:15:00+00:00",
        });
        return jsonResp(buildStatusResp("en-IN"));
      }
      return jsonResp({}, 404);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/review"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    expect(container.textContent).toContain("READY TO SUBMIT");
    expect(container.textContent).toContain("Submit MahaDBT");

    const submitConfirmBtn = Array.from(container.querySelectorAll('button[type="submit"]')).find(
      (b) => b.textContent?.includes("Confirm Citizen Submission")
    ) as HTMLButtonElement | undefined;
    expect(submitConfirmBtn?.disabled).toBe(true);

    // Check explicit confirmation checkbox + submit
    const checkbox = container.querySelector('input[type="checkbox"]') as HTMLInputElement;
    await act(async () => {
      checkbox.click();
    });
    expect(submitConfirmBtn?.disabled).toBe(false);

    await act(async () => {
      submitConfirmBtn?.closest("form")?.dispatchEvent(
        new Event("submit", { bubbles: true, cancelable: true })
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    // Arrives at Stage 7 /follow-up timeline
    expect(container.textContent).toContain("Stage 7 — Submission Guidance & Tracking");
    expect(container.textContent).toContain("MH2***3456");
    expect(container.textContent).toContain("CITIZEN-REPORTED");
    expect(container.textContent).toContain("30-45 days");

    // Report correction event on /follow-up
    const recordBtn = Array.from(container.querySelectorAll('button[type="submit"]')).find((b) =>
      b.textContent?.includes("Record Self-Reported Status Event")
    );
    await act(async () => {
      recordBtn?.closest("form")?.dispatchEvent(
        new Event("submit", { bubbles: true, cancelable: true })
      );
    });
    expect(container.textContent).toContain("CORRECTION_REPORTED");
    expect(container.textContent).toContain("COR***9999");

    // Switch to Marathi on /follow-up via header language modal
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
    expect(container.textContent).toContain("राजर्षी शाहू योजना");
  });
});
