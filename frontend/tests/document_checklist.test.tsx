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
  request_id: "req-docs-ui",
};

function jsonResp(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Stage 5 /documents Document Readiness Checklist & Local OCR UI", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_docs_001", guestToken: "mock-guest-token" })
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

  it("supports group-based readiness, alternative selection, expiry inputs, local OCR confirmation gate, and Marathi switching", async () => {
    let domicileStatus = "NOT_PROVIDED";
    let rationStatus = "NOT_PROVIDED";
    let ocrConfirmed = false;

    const buildReqs = (loc = "en-IN") => {
      const grpSatisfied = domicileStatus === "CONFIRMED_PRESENT" || rationStatus === "CONFIRMED_PRESENT";
      const satGroups = grpSatisfied ? 1 : 0;
      const pct = satGroups === 1 ? 100.0 : 0.0;
      return {
        session_id: "sess_docs_001",
        locale: loc,
        scheme_id: "sch_shahu",
        scheme_version_id: "sch_shahu__v1",
        scheme_title: loc === "mr-IN" ? "राजर्षी शाहू शिष्यवृत्ती" : "Rajarshi Shahu Fee Scheme",
        groups: [
          {
            group_id: "grp_res",
            title: loc === "mr-IN" ? "निवास पुरावा" : "Residence Proof (Any 1 of 2)",
            min_required: 1,
            is_mandatory: true,
            applicability: "required",
            condition_description: null,
            group_status: grpSatisfied ? "CONFIRMED_PRESENT" : "NOT_PROVIDED",
            satisfied_count:
              (domicileStatus === "CONFIRMED_PRESENT" ? 1 : 0) +
              (rationStatus === "CONFIRMED_PRESENT" ? 1 : 0),
            is_group_satisfied: grpSatisfied,
            counts_toward_readiness: true,
            selected_alternative_id: rationStatus === "CONFIRMED_PRESENT" ? "dt_ration" : null,
            source_version_id: "src_1",
            members: [
              {
                document_type_id: "dt_domicile",
                code: "mh_domicile",
                label: loc === "mr-IN" ? "अधिवास प्रमाणपत्र" : "Maharashtra Domicile Certificate",
                issuer: "Tahsildar / SDO",
                validity_days: null,
                is_preferred: true,
                generated_during_application: false,
                note: null,
                status: domicileStatus,
                reported_available: domicileStatus === "CONFIRMED_PRESENT",
                expiry_date: domicileStatus === "POSSIBLY_EXPIRED" ? "2024-01-01" : null,
                confirmed_fields: {},
                ocr_confidence: ocrConfirmed ? 0.85 : null,
                mismatch_notes: [],
                is_synthetic_sample: ocrConfirmed,
                group_satisfied_by_this: domicileStatus === "CONFIRMED_PRESENT",
              },
              {
                document_type_id: "dt_ration",
                code: "ration_card",
                label: loc === "mr-IN" ? "रेशन कार्ड" : "Maharashtra Ration Card",
                issuer: "Food Dept",
                validity_days: null,
                is_preferred: false,
                generated_during_application: false,
                note: null,
                status: rationStatus,
                reported_available: rationStatus === "CONFIRMED_PRESENT",
                expiry_date: null,
                confirmed_fields: {},
                ocr_confidence: null,
                mismatch_notes: [],
                is_synthetic_sample: false,
                group_satisfied_by_this: rationStatus === "CONFIRMED_PRESENT",
              },
            ],
          },
        ],
        summary: {
          applicable_groups_total: 1,
          satisfied_groups_count: satGroups,
          missing_or_incomplete_groups: 1 - satGroups,
          conditional_unconfirmed_groups: 0,
          not_applicable_groups: 0,
          readiness_percent: pct,
          overall_ready: grpSatisfied,
          separate_from_eligibility_note: "Separate from eligibility.",
        },
        ocr_enabled: true,
        image_ocr_available: false,
        max_upload_bytes: 5242880,
        voice_summary_text:
          loc === "mr-IN"
            ? "१ पैकी १ कागदपत्र गट पूर्ण."
            : `${satGroups} of 1 required document groups satisfied.`,
        disclaimer: "Does not claim authenticity or government acceptance.",
      };
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_docs_001") && method === "GET") {
        return jsonResp({
          id: "sess_docs_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "document_resolution",
          selected_scheme_id: "sch_shahu",
          selected_scheme_version_id: "sch_shahu__v1",
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_docs_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        return jsonResp({
          id: "sess_docs_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "document_resolution",
          selected_scheme_id: "sch_shahu",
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
      if (url.endsWith("/api/v1/documents/ocr-extract") && method === "POST") {
        return jsonResp({
          session_id: "sess_docs_001",
          document_type_id: "dt_domicile",
          filename: "synthetic_doc.pdf",
          content_type: "application/pdf",
          extraction_engine: "pypdf_local",
          status: "extracted_unconfirmed",
          confidence: 0.85,
          extracted_fields: { masked_identifier: "XXXX-XXXX-9012" },
          detected_expiry_date: "2028-01-01",
          warnings: [],
          persisted_file: false,
          transmitted_to_external_ai: false,
          requires_explicit_confirmation: true,
          disclaimer: "OCR never proves authenticity or government acceptance.",
        });
      }
      if (url.endsWith("/api/v1/documents/check") && method === "POST") {
        const b = JSON.parse(String(init?.body)) as {
          document_type_id: string;
          action: string;
          expiry_date?: string | null;
          explicit_confirmation: boolean;
        };
        if (b.document_type_id === "dt_ration" && b.action === "confirm_available") {
          rationStatus = "CONFIRMED_PRESENT";
        } else if (b.document_type_id === "dt_domicile" && b.action === "confirm_ocr") {
          expect(b.explicit_confirmation).toBe(true);
          domicileStatus = "CONFIRMED_PRESENT";
          ocrConfirmed = true;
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

    expect(container.textContent).toContain("0 of 1 applicable document groups satisfied (0%)");

    // 1. Confirm alternative document (Maharashtra Ration Card) -> satisfies entire group (100%)
    const confirmBtns = Array.from(container.querySelectorAll("button")).filter((b) =>
      b.textContent?.includes("Confirm Available")
    );
    expect(confirmBtns.length).toBe(2);
    await act(async () => {
      confirmBtns[1]?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(container.textContent).toContain("1 of 1 applicable document groups satisfied (100%)");
    expect(container.textContent).toContain("ALL MANDATORY GROUPS READY");

    // 2. Upload synthetic file -> displays UNCONFIRMED preview banner with masked ID before saving!
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement;
    expect(fileInput).toBeTruthy();
    const fakePdf = new File(["%PDF-1.4\n"], "synthetic_doc.pdf", { type: "application/pdf" });
    Object.defineProperty(fileInput, "files", { value: [fakePdf], configurable: true });
    await act(async () => {
      fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    });

    expect(container.textContent).toContain("Unconfirmed Local Extraction Preview");
    expect(container.textContent).toContain("XXXX-XXXX-9012");
    expect(ocrConfirmed).toBe(false);

    const confirmOcrBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm & Save Extracted Details")
    );
    await act(async () => {
      confirmOcrBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(ocrConfirmed).toBe(true);

    // 3. Language switch to Marathi via header language modal updates checklist UI cleanly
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
    expect(container.textContent).toContain("कागदपत्र गट सज्जता प्रगती");
  });
});
