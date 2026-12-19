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
  request_id: "req-copilot-ui",
};

describe("Prompt 22 Stage-Aware Grounded Copilot across Journey Routes", () => {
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

  it("opens copilot on /documents, requires confirmation for proposed action, and switches locale", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_conv_001", guestToken: "conv-token" })
    );

    let confirmedDoc = false;
    let patchCalls = 0;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.includes("/api/v1/health")) return jsonResp(MOCK_HEALTH);
      if (url.includes("/api/v1/sessions/sess_conv_001") && method === "GET") {
        return jsonResp({
          id: "sess_conv_001",
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "document_resolution",
          selected_scheme_id: null,
          confirmed_facts_count: 1,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.includes("/api/v1/sessions/sess_conv_001") && method === "PATCH") {
        const b = JSON.parse(String(init?.body)) as Record<string, unknown>;
        return jsonResp({
          id: "sess_conv_001",
          locale: (b.locale as string) || "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "document_resolution",
          confirmed_facts_count: 1,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      if (url.endsWith("/api/v1/conversation/message") && method === "POST") {
        const body = JSON.parse(String(init?.body)) as { stage: string; locale: string };
        return jsonResp({
          session_id: "sess_conv_001",
          stage: body.stage,
          locale: body.locale,
          reply_text: "You can obtain Maharashtra Domicile via Aaple Sarkar (aaplesarkar.mahaonline.gov.in).",
          source_references: [
            {
              source_version_id: "src_aaple_v1",
              source_url: "https://aaplesarkar.mahaonline.gov.in/",
              publisher: "MahaOnline",
              retrieved_at: "2026-12-18T10:00:00+00:00",
            },
          ],
          suggested_actions: [
            {
              action_id: "act_doc_1",
              action_type: "confirm_document",
              label: "Confirm Domicile Certificate Ready",
              description: "Saves confirmed status only after your click.",
              route: "/documents",
              requires_explicit_confirmation: true,
              payload: { document_type_id: "dt_domicile" },
            },
          ],
          clarifying_questions: ["Do you already have a signed digital PDF?"],
          navigation_recommendation: {
            route: "/apply",
            stage: "application_guide",
            label: "Stage 4 Application Guide",
            reason: "Return to application steps once documents are confirmed.",
          },
          refusal_reason: null,
          provider_used: "sarvam",
          model_used: "sarvam-105b",
          fallback_used: false,
          grounded: true,
          disclaimer: "Grounded informational guidance only.",
        });
      }
      if (url.endsWith("/api/v1/documents/check") && method === "POST") {
        patchCalls += 1;
        confirmedDoc = true;
        return jsonResp({ session_id: "sess_conv_001" });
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

    // 1. Open Stage Copilot drawer
    const openBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Open Stage Copilot")
    );
    expect(openBtn).toBeTruthy();
    await act(async () => {
      openBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    // 2. Click stage quick prompt to populate composer & submit message
    const quickBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("missing prerequisite certificates")
    );
    await act(async () => {
      quickBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    const submitBtn = Array.from(container.querySelectorAll('button[type="submit"]')).find((b) =>
      b.textContent?.includes("Send")
    );
    await act(async () => {
      submitBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    expect(container.textContent).toContain("Aaple Sarkar");
    expect(container.textContent).toContain("MahaOnline");
    expect(container.textContent).toContain("Confirm Domicile Certificate Ready");
    // Document NOT modified without explicit click!
    expect(confirmedDoc).toBe(false);
    expect(patchCalls).toBe(0);

    // 3. Citizen explicitly confirms proposed action -> calls /api/v1/documents/check
    const confirmActionBtn = Array.from(container.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Confirm & Apply")
    );
    await act(async () => {
      confirmActionBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(confirmedDoc).toBe(true);
    expect(container.textContent).toContain("Action confirmed and applied");

    // 4. Switch language to Marathi cleanly via header language modal preserving drawer turns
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
    const closeBtn = container.querySelector<HTMLButtonElement>('[role="dialog"] button[aria-label]');
    await act(async () => {
      closeBtn?.click();
    });
    expect(container.textContent).toContain("सहायक लपवा");
  });
});
