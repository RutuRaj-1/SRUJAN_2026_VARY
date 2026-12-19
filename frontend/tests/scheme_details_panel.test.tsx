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
  request_id: "req-det-ui",
};

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Stage 3 /schemes Expandable Verified Scheme Details UI", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_det_001", guestToken: "mock-guest-token" })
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

  it("expands details with SourceStatus, EvidenceLink, conditional docs, unavailable notices, and spoken summary", async () => {
    let activeStage = "scheme_detail";

    const shortlistItem = {
      evaluation_id: "eval_1",
      scheme_id: "sch_rcsm",
      scheme_version_id: "sch_rcsm__v1",
      revision: 2,
      primary_domain_id: "education",
      official_name: "Rajarshi Shahu Fee Scholarship",
      localized_title: "Rajarshi Shahu Fee Scholarship",
      localized_summary: "Fee waiver summary",
      eligibility_overview: "MH domicile & income <= 8L",
      beneficiary_type: "student",
      jurisdiction: { level: "state", state_codes: ["MH"], district_codes: [] },
      application_channel: "official_portal",
      coverage_status: "WORKFLOW_READY",
      coverage_level: "complete",
      official_url: "https://mahadbt.maharashtra.gov.in/",
      benefit_summary: {
        benefit_type: "tuition_reimbursement",
        amount_inr: null,
        amount_description: { "en-IN": "50% CAP tuition fee waiver" },
        recurring: true,
      },
      overall_status: "PASS",
      relevance_score: 10.5,
      satisfied_conditions: [
        {
          rule_id: "r1",
          field_key: "residency_state",
          result: "PASS",
          reason_code: "MH_DOMICILE",
          source_version_id: "src_1",
        },
      ],
      failed_conditions: [],
      missing_facts: [],
      contradictory_fields: [],
      reason_codes: ["MH_DOMICILE"],
      source_references: [
        {
          source_version_id: "src_1",
          source_url: "https://mahadbt.maharashtra.gov.in/",
          publisher: "DHE Maharashtra",
          retrieved_at: "2026-12-18T08:00:00+00:00",
        },
      ],
      document_requirements: [],
      evaluated_at: "2026-12-18T10:05:00+00:00",
    };

    const detailsPayload = (loc = "en-IN") => ({
      session_id: "sess_det_001",
      locale: loc,
      scheme_id: "sch_rcsm",
      scheme_version_id: "sch_rcsm__v1",
      revision: 2,
      primary_domain_id: "education",
      official_name: "Rajarshi Shahu Fee Scholarship",
      localized_title:
        loc === "mr-IN"
          ? "राजर्षी शाहू शुल्क शिष्यवृत्ती"
          : "Rajarshi Shahu Fee Scholarship",
      aliases: [],
      overview_summary:
        loc === "mr-IN"
          ? "CAP प्रवेशित विद्यार्थ्यांसाठी शुल्क प्रतिपूर्ती."
          : "Tuition fee reimbursement for CAP students.",
      eligibility_overview: "MH domicile & CAP admission.",
      important_notes: ["Verify current AY 2026-27 MahaDBT portal rules."],
      benefit_summary: shortlistItem.benefit_summary,
      beneficiary_type: "student",
      jurisdiction: shortlistItem.jurisdiction,
      coverage_status: "WORKFLOW_READY",
      coverage_level: "complete",
      criteria: [
        {
          rule_id: "r1",
          field_key: "residency_state",
          operator: "EQ",
          expected_summary: "residency_state EQ MH",
          reason_code: "MH_DOMICILE",
          source_version_id: "src_1",
          is_exclusion: false,
        },
      ],
      exclusions: [
        {
          rule_id: "r_excl",
          field_key: "receiving_other_scholarship",
          operator: "NOT(EQ)",
          expected_summary: "receiving_other_scholarship EQ True",
          reason_code: "NO_DUAL_SCHOLARSHIP",
          source_version_id: "src_1",
          is_exclusion: true,
        },
      ],
      personalized_assessment: {
        overall_status: "PASS",
        evaluation_id: "eval_1",
        satisfied_conditions: shortlistItem.satisfied_conditions,
        failed_conditions: [],
        missing_facts: [],
        contradictory_fields: [],
        evaluated_at: "2026-12-18T10:05:00+00:00",
      },
      document_groups: [
        {
          group_id: "grp_cap_fresh",
          title: loc === "mr-IN" ? "CAP प्रवेश पत्र" : "CAP Allotment Letter",
          min_required: 1,
          is_mandatory: false,
          applicability: "applicable_confirmed",
          condition_description: "application_type EQ fresh",
          source_version_id: "src_1",
          availability_assumed: false,
          members: [
            {
              document_type_id: "dt_cap",
              code: "cap_letter",
              label: "CAP Seat Allotment Letter",
              issuer: "CET Cell",
              validity_days: null,
              is_preferred: true,
              note: null,
            },
          ],
        },
      ],
      application_channel: "official_portal",
      official_url: "https://mahadbt.maharashtra.gov.in/",
      portal_deep_links: [
        "https://mahadbt.maharashtra.gov.in/",
        "https://mahadbt.maharashtra.gov.in/Login/Login",
      ],
      effective_from: null,
      effective_to: "2027-03-31",
      application_deadline: null,
      processing_timeline: null,
      official_contact_info: null,
      issuing_authority: "DHE Maharashtra",
      published_at: "2026-12-18T09:00:00+00:00",
      last_reviewed_at: "2026-12-18T09:30:00+00:00",
      freshness_status: "fresh",
      source_references: [
        {
          source_version_id: "src_1",
          source_id: "src",
          version: 1,
          url: "https://mahadbt.maharashtra.gov.in/",
          publisher: "DHE Maharashtra",
          document_title: "Official MahaDBT GR",
          evidence_locator: "GR-2026-SEC-4",
          retrieved_at: "2026-12-18T08:00:00+00:00",
          reviewed_at: "2026-12-18T09:30:00+00:00",
          effective_from: null,
          effective_to: "2027-03-31",
          approval_state: "APPROVED",
          freshness_state: "fresh",
        },
      ],
      availability: {
        has_amount_inr: false,
        has_application_deadline: false,
        has_processing_timeline: false,
        has_official_contact: false,
        has_document_requirements: true,
        has_important_notes: true,
      },
      spoken_explanation:
        loc === "mr-IN"
          ? "राजर्षी शाहू शुल्क शिष्यवृत्ती माहिती."
          : "Rajarshi Shahu Fee Scholarship details.",
      disclaimer: "Verified facts only; unavailable items marked clearly.",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_det_001") && method === "GET") {
        return jsonResp({
          id: "sess_det_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: activeStage,
          selected_scheme_id: "sch_rcsm",
          selected_scheme_version_id: "sch_rcsm__v1",
          confirmed_facts_count: 3,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_det_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        if (b.active_stage) activeStage = String(b.active_stage);
        return jsonResp({
          id: "sess_det_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: activeStage,
          selected_scheme_id: "sch_rcsm",
          confirmed_facts_count: 3,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/schemes/shortlist") && method === "GET") {
        return jsonResp({
          session_id: "sess_det_001",
          locale: "en-IN",
          eligible: [shortlistItem],
          potentially_eligible: [],
          unmet: [],
          skipped_candidates: [],
          counts: { eligible: 1, potentially_eligible: 0, unmet: 0, total: 1 },
          selected_scheme_id: "sch_rcsm",
          selected_scheme_version_id: "sch_rcsm__v1",
          invalidated_evaluation_ids: [],
          refreshed_due_to_stale: false,
          voice_summary_text: "1 eligible scheme.",
          disclaimer: "Preliminary only.",
        });
      }
      if (url.includes("/api/v1/schemes/sch_rcsm/details") && method === "GET") {
        const loc = new URL(url, "http://localhost").searchParams.get("locale") || "en-IN";
        return jsonResp(detailsPayload(loc));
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

    const viewDetailsBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("View Complete Details")
    );
    expect(viewDetailsBtn).toBeTruthy();

    await act(async () => {
      viewDetailsBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    // SourceStatus, EvidenceLink, Exclusions, Conditional Docs, Deep links & Honest Unavailable notices
    expect(container.textContent).toContain("VERIFIED FRESH");
    expect(container.textContent).toContain("GR-2026-SEC-4");
    expect(container.textContent).toContain("NO_DUAL_SCHOLARSHIP");
    expect(container.textContent).toContain("APPLICABLE (CONFIRMED FACTS)");
    expect(container.textContent).toContain("CAP Seat Allotment Letter");
    expect(container.textContent).toContain("Unavailable in verified records");
    expect(container.textContent).toContain("https://mahadbt.maharashtra.gov.in/Login/Login");

    const extLinks = Array.from(container.querySelectorAll('a[target="_blank"]'));
    expect(extLinks.every((a) => a.getAttribute("rel") === "noopener noreferrer")).toBe(true);

    // Language switch via header language modal automatically refreshes details in Marathi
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
    expect(container.textContent).toContain("राजर्षी शाहू शुल्क शिष्यवृत्ती");

    // Close details back to shortlist cleanly
    const backShortlistBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("← यादीकडे परत जा")
    );
    expect(backShortlistBtn).toBeTruthy();
    await act(async () => {
      backShortlistBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).not.toContain("GR-2026-SEC-4");
  });
});
