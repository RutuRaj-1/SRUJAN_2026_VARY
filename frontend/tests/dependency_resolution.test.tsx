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
  request_id: "req-dg-ui",
};

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Stage 5 /documents Dependency Graph & Prioritized Resolution UI", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_dg_001", guestToken: "mock-guest-token" })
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

  it("visualizes dependency graph, recommends shortest path, updates availability, and recomputes dynamically", async () => {
    let domicileResolved = false;

    const buildReqs = (loc = "en-IN") => ({
      session_id: "sess_dg_001",
      locale: loc,
      scheme_id: "sch_1",
      scheme_version_id: "sch_1__v1",
      scheme_title: loc === "mr-IN" ? "शाहू शिष्यवृत्ती" : "Shahu Scholarship",
      groups: [
        {
          group_id: "grp_dom",
          title: loc === "mr-IN" ? "अधिवास गट" : "Domicile Proof",
          min_required: 1,
          is_mandatory: true,
          applicability: "required",
          condition_description: null,
          group_status: domicileResolved ? "CONFIRMED_PRESENT" : "NOT_PROVIDED",
          satisfied_count: domicileResolved ? 1 : 0,
          is_group_satisfied: domicileResolved,
          counts_toward_readiness: true,
          selected_alternative_id: domicileResolved ? "dt_domicile" : null,
          source_version_id: "src_1",
          members: [
            {
              document_type_id: "dt_domicile",
              code: "domicile",
              label: loc === "mr-IN" ? "महाराष्ट्र अधिवास" : "Maharashtra Domicile",
              issuer: "Tahsildar",
              validity_days: null,
              is_preferred: true,
              generated_during_application: false,
              note: null,
              status: domicileResolved ? "CONFIRMED_PRESENT" : "NOT_PROVIDED",
              reported_available: domicileResolved,
              expiry_date: null,
              confirmed_fields: {},
              ocr_confidence: null,
              mismatch_notes: [],
              is_synthetic_sample: false,
              group_satisfied_by_this: domicileResolved,
            },
          ],
        },
      ],
      summary: {
        applicable_groups_total: 1,
        satisfied_groups_count: domicileResolved ? 1 : 0,
        missing_or_incomplete_groups: domicileResolved ? 0 : 1,
        conditional_unconfirmed_groups: 0,
        not_applicable_groups: 0,
        readiness_percent: domicileResolved ? 100.0 : 0.0,
        overall_ready: domicileResolved,
        separate_from_eligibility_note: "Separate",
      },
      ocr_enabled: false,
      image_ocr_available: false,
      max_upload_bytes: 5242880,
      voice_summary_text: domicileResolved ? "Ready" : "Domicile needed.",
      disclaimer: "Disclaimer",
    });

    const buildResolution = (loc = "en-IN") => ({
      session_id: "sess_dg_001",
      locale: loc,
      scheme_id: "sch_1",
      scheme_version_id: "sch_1__v1",
      scheme_title: loc === "mr-IN" ? "शाहू शिष्यवृत्ती" : "Shahu Scholarship",
      readiness_summary: buildReqs(loc).summary,
      tasks: domicileResolved
        ? []
        : [
            {
              task_id: "task_res_dt_aadhaar",
              order: 1,
              target_document_id: "dt_aadhaar",
              target_document_label: loc === "mr-IN" ? "आधार कार्ड" : "Aadhaar Card",
              task_status: "available",
              action_relation: "ISSUED_BY",
              required_before_submission: true,
              generated_during_application: false,
              service_available: true,
              service_id: "svc_uidai",
              service_title: "UIDAI Service",
              jurisdiction: { level: "central", state_codes: [], district_codes: [] },
              issuing_authority: "UIDAI",
              official_url: "https://myaadhaar.uidai.gov.in/",
              offline_channel: "Aadhaar Seva Kendra",
              known_fee_inr: 50,
              known_timeline_text: "Up to 15 days",
              application_procedure: ["Book appointment and update address."],
              prerequisite_document_ids: [],
              prerequisite_document_labels: [],
              unblocked_target_ids: ["dt_domicile"],
              group_ids: ["grp_dom"],
              source_references: [],
              voice_explanation: "Step 1: Obtain Aadhaar.",
            },
            {
              task_id: "task_res_dt_domicile",
              order: 2,
              target_document_id: "dt_domicile",
              target_document_label: loc === "mr-IN" ? "महाराष्ट्र अधिवास" : "Maharashtra Domicile",
              task_status: "blocked",
              action_relation: "ISSUED_BY",
              required_before_submission: true,
              generated_during_application: false,
              service_available: true,
              service_id: "svc_dom",
              service_title: "Aaple Sarkar Domicile",
              jurisdiction: { level: "state", state_codes: ["MH"], district_codes: [] },
              issuing_authority: "Tahsildar MH",
              official_url: "https://aaplesarkar.mahaonline.gov.in/",
              offline_channel: "Setu Center",
              known_fee_inr: null,
              known_timeline_text: "15 working days",
              application_procedure: ["Apply with Aadhaar."],
              prerequisite_document_ids: ["dt_aadhaar"],
              prerequisite_document_labels: ["Aadhaar Card"],
              unblocked_target_ids: [],
              group_ids: ["grp_dom"],
              source_references: [],
              voice_explanation: "Step 2: Apply for Domicile.",
            },
          ],
      completed_tasks_skipped_count: domicileResolved ? 1 : 0,
      before_submission_doc_ids: ["dt_domicile"],
      generated_in_app_doc_ids: [],
      alternative_recommendations: [
        {
          group_id: "grp_dom",
          group_title: "Domicile Proof",
          recommended_document_id: "dt_domicile",
          recommended_document_label: "Maharashtra Domicile",
          alternatives: [
            {
              document_type_id: "dt_domicile",
              label: "Maharashtra Domicile",
              current_doc_status: domicileResolved ? "CONFIRMED_PRESENT" : "NOT_PROVIDED",
              steps_required: domicileResolved ? 0 : 2,
              is_recommended: true,
              service_available: true,
              generated_during_application: false,
              summary_reason: "2-step dependency chain",
            },
          ],
        },
      ],
      graph_nodes: [
        {
          node_id: "document_type:dt_domicile",
          node_type: "document_type",
          ref_id: "dt_domicile",
          label: "Maharashtra Domicile",
          status: domicileResolved ? "resolved" : "blocked",
          required_before_submission: true,
          generated_during_application: false,
          is_recommended_path: true,
        },
        {
          node_id: "prerequisite_service:svc_dom",
          node_type: "prerequisite_service",
          ref_id: "svc_dom",
          label: "Aaple Sarkar Domicile",
          status: "available",
          required_before_submission: true,
          generated_during_application: false,
          is_recommended_path: true,
          official_url: "https://aaplesarkar.mahaonline.gov.in/",
        },
      ],
      graph_edges: [
        {
          edge_id: "e1",
          from_node_id: "document_type:dt_domicile",
          to_node_id: "prerequisite_service:svc_dom",
          relation: "ISSUED_BY",
          in_recommended_path: true,
          is_cycle_edge: false,
        },
      ],
      cycles_detected: [],
      unavailable_service_doc_ids: [],
      voice_summary_text: domicileResolved ? "Zero obstacles." : "2 ordered steps identified.",
      disclaimer: "Verified services only.",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_dg_001") && method === "GET") {
        return jsonResp({
          id: "sess_dg_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "document_resolution",
          selected_scheme_id: "sch_1",
          selected_scheme_version_id: "sch_1__v1",
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_dg_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        return jsonResp({
          id: "sess_dg_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "document_resolution",
          selected_scheme_id: "sch_1",
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/documents/requirements") && method === "GET") {
        const loc = new URL(url, "http://localhost").searchParams.get("locale") || "en-IN";
        return jsonResp(buildReqs(loc));
      }
      if (url.includes("/api/v1/documents/resolution") && method === "GET") {
        const loc = new URL(url, "http://localhost").searchParams.get("locale") || "en-IN";
        return jsonResp(buildResolution(loc));
      }
      if (url.endsWith("/api/v1/documents/check") && method === "POST") {
        const b = JSON.parse(String(init?.body)) as { document_type_id: string };
        if (b.document_type_id === "dt_domicile") {
          domicileResolved = true;
        }
        return jsonResp(buildReqs("en-IN"));
      }
      return jsonResp({}, 404);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/documents"]}>
          <App />
        </MemoryRouter>
      );
    });
    await act(async () => {
      await vi.dynamicImportSettled();
    });

    // Graph nodes, edges, shortest path & topological ordered steps rendered
    expect(container.textContent).toContain("Interactive Document & Service Dependency Graph");
    expect(container.textContent).toContain("ISSUED_BY");
    expect(container.textContent).toContain("Unblocks: dt_domicile");
    expect(container.textContent).toContain("STEP 1");
    expect(container.textContent).toContain("STEP 2");
    expect(container.textContent).toContain("BLOCKED BY PREREQ");

    // Safe new-tab official portal link
    const portalLink = Array.from(container.querySelectorAll('a[target="_blank"]')).find((a) =>
      a.textContent?.includes("Open Official Portal")
    );
    expect(portalLink?.getAttribute("rel")).toBe("noopener noreferrer");

    // Mark Domicile Acquired -> recomputes resolution & skips completed steps!
    const markResolvedBtns = Array.from(container.querySelectorAll("button")).filter((b) =>
      b.textContent?.includes("Mark Acquired / Available")
    );
    await act(async () => {
      markResolvedBtns[1]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(domicileResolved).toBe(true);
    expect(container.textContent).toContain("Zero document obstacles remain!");

    // Language switch to Marathi via header language modal updates dependency view heading cleanly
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
    expect(container.textContent).toContain("बुद्धिमान कागदपत्र अवलंबित्व व अडचण निवारण");
  });
});
