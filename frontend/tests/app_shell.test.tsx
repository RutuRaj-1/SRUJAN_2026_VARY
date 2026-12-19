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
  demo_mode: false,
  dependencies: {
    firestore_configured: true,
    firestore_emulator: false,
    firestore_connected: true,
    firestore_state: "connected",
    firestore_auth_mode: "service_account",
    sarvam_configured: false,
    gemini_configured: false,
  },
  timestamp_utc: "2026-12-18T10:00:00+00:00",
  request_id: "req-test-1",
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("JANSETU AI Unified Voice-First App Shell", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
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

  it("enforces inline consent before creating session on /, starts unified conversation, and preserves state on mid-journey locale switch", async () => {
    let createdSession = {
      id: "sess_test1234567890",
      owner_id: null,
      locale: "en-IN",
      voice_output_enabled: false,
      consent_accepted: true,
      active_stage: "need_intake",
      confirmed_need_query: null,
      confirmed_domain_id: null,
      confirmed_state_code: null,
      candidate_scheme_ids: [] as string[],
      candidate_scheme_version_ids: [] as string[],
      selected_scheme_id: null,
      selected_scheme_version_id: null,
      active_plan_id: null,
      confirmed_facts_count: 2,
      created_at: "2026-12-18T10:00:00+00:00",
      updated_at: "2026-12-18T10:00:00+00:00",
      expires_at: "2026-12-25T10:00:00+00:00",
    };
    let postSessionCount = 0;

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.includes("/api/v1/health")) {
        return makeJsonResponse(MOCK_HEALTH);
      }
      if (url.endsWith("/api/v1/sessions") && method === "POST") {
        postSessionCount += 1;
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        createdSession = {
          ...createdSession,
          locale: String(body.locale),
          voice_output_enabled: Boolean(body.voice_output_enabled),
          consent_accepted: Boolean(body.consent_accepted),
        };
        return makeJsonResponse(
          { session: createdSession, guest_token: "tok_guest_test_abc" },
          201
        );
      }
      if (url.includes(`/api/v1/sessions/${createdSession.id}`) && method === "PATCH") {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        createdSession = { ...createdSession, ...body };
        return makeJsonResponse(createdSession);
      }
      if (url.includes(`/api/v1/sessions/${createdSession.id}`) && method === "GET") {
        return makeJsonResponse(createdSession);
      }
      if (url.includes("/api/v1/conversation/history")) {
        return makeJsonResponse({
          session_id: createdSession.id,
          turns: [],
          total_count: 0,
          max_persisted_turns: 40,
        });
      }
      if (url.endsWith("/api/v1/conversation/message") && method === "POST") {
        return makeJsonResponse({
          session_id: createdSession.id,
          stage: "need_intake",
          locale: createdSession.locale,
          reply_text: "Verified senior pension matches are ready.",
          source_references: [],
          suggested_actions: [],
          clarifying_questions: [],
          navigation_recommendation: null,
          refusal_reason: null,
          provider_used: "grounded_fallback",
          model_used: null,
          fallback_used: true,
          grounded: true,
          disclaimer: "Informational guidance only.",
          discovery_candidates: [],
          discovery_ambiguous: false,
          discovery_no_match: false,
          discovery_catalogue_empty: false,
          inferred_facts: [],
        });
      }
      return makeJsonResponse({}, 404);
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

    // First visit opens 7-language welcome modal; pick English & Continue
    const modal = container.querySelector('[role="dialog"]');
    expect(modal).toBeTruthy();
    const englishModalBtn = modal!.querySelector<HTMLButtonElement>('button[lang="en-IN"]');
    await act(async () => {
      englishModalBtn?.click();
    });
    const modalContinue = Array.from(modal!.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Continue")
    );
    await act(async () => {
      modalContinue?.click();
    });
    expect(container.querySelector('[role="dialog"]')).toBeNull();
    expect(postSessionCount).toBe(0);

    // Permanent left sidebar must NOT exist; horizontal 7-step nav box is present
    expect(container.querySelector("aside")).toBeNull();
    expect(container.querySelector("nav")).toBeTruthy();

    // Try submitting a query without checking consent -> blocked cleanly, ZERO session calls
    const composer = container.querySelector("textarea") as HTMLTextAreaElement;
    expect(composer).toBeTruthy();
    const setter = Object.getOwnPropertyDescriptor(
      HTMLTextAreaElement.prototype,
      "value"
    )?.set;
    await act(async () => {
      setter?.call(composer, "Senior citizen pension help");
      composer.dispatchEvent(new Event("input", { bubbles: true }));
    });
    const submitBtn = Array.from(container.querySelectorAll('button[type="submit"]')).find((b) =>
      b.textContent?.includes("Send")
    );
    await act(async () => {
      submitBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(postSessionCount).toBe(0);
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "informational & privacy notice"
    );

    // Accept consent checkbox -> submits & creates guest session lazily
    const checkboxes = container.querySelectorAll<HTMLInputElement>('input[type="checkbox"]');
    expect(checkboxes.length).toBeGreaterThanOrEqual(2);
    await act(async () => {
      checkboxes[0]?.click();
    });
    const sendAfterConsent = Array.from(container.querySelectorAll('button[type="submit"]')).find((b) =>
      b.textContent?.includes("Send")
    );
    await act(async () => {
      sendAfterConsent?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(postSessionCount).toBe(1);
    expect(container.textContent).toContain("Verified senior pension matches are ready.");

    // Switch locale mid-journey to Hindi via header language modal trigger -> preserves confirmed_facts_count & calls PATCH
    const langBtn = container.querySelector<HTMLButtonElement>('header button[aria-label]');
    await act(async () => {
      langBtn?.click();
    });
    const hindiSwitch = Array.from(container.querySelectorAll('[role="dialog"] button')).find(
      (btn) => btn.textContent?.includes("हिन्दी")
    );
    expect(hindiSwitch).toBeTruthy();
    await act(async () => {
      hindiSwitch?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const closeLangBtn = container.querySelector<HTMLButtonElement>('[role="dialog"] button[aria-label*="Close"]');
    await act(async () => {
      closeLangBtn?.click();
    });
    expect(window.localStorage.getItem(LOCALE_STORAGE_KEY)).toBe("hi-IN");
    expect(createdSession.locale).toBe("hi-IN");
    expect(createdSession.confirmed_facts_count).toBe(2);
    expect(fetchMock).toHaveBeenCalled();
  });

  it("resumes same-browser session cleanly and clears invalid 403 credentials", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_resumed_999", guestToken: "valid-token-999" })
    );

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.includes("/api/v1/health")) {
        return makeJsonResponse(MOCK_HEALTH);
      }
      if (url.includes("/api/v1/conversation/history")) {
        return makeJsonResponse({
          session_id: "sess_resumed_999",
          turns: [],
          total_count: 0,
          max_persisted_turns: 40,
        });
      }
      if (url.includes("/api/v1/sessions/sess_resumed_999")) {
        return makeJsonResponse({
          id: "sess_resumed_999",
          owner_id: null,
          locale: "en-IN",
          voice_output_enabled: false,
          consent_accepted: true,
          active_stage: "eligibility",
          selected_scheme_id: null,
          selected_scheme_version_id: null,
          active_plan_id: null,
          confirmed_facts_count: 2,
          created_at: "2026-12-18T10:00:00+00:00",
          updated_at: "2026-12-18T10:05:00+00:00",
          expires_at: "2026-12-25T10:00:00+00:00",
        });
      }
      return makeJsonResponse({}, 404);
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

    expect(container.textContent).toContain("Welcome back");
    expect(container.textContent).toContain("Eligibility Assessment");
    expect(container.textContent).not.toContain("sess_resumed_999");

    // Verify invalid 403 session token wipes credentials safely
    await act(async () => {
      root.unmount();
    });
    vi.restoreAllMocks();
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_stolen_1", guestToken: "wrong-token" })
    );
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      if (String(input).includes("/api/v1/health")) {
        return makeJsonResponse(MOCK_HEALTH);
      }
      return makeJsonResponse({ message: "Unauthorized" }, 403);
    });

    root = createRoot(container);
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

    expect(window.localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("403");
  });

  it("renders unified /, /need compatibility, all 7 workflow stages, and progression gates in horizontal nav", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(makeJsonResponse(MOCK_HEALTH));

    const routes = [
      { path: "/", expected: "What government service or problem can we help you with today?" },
      { path: "/need", expected: "What government service or problem can we help you with today?" },
      { path: "/eligibility", expected: "Stage 2" },
      { path: "/schemes", expected: "Stage 3" },
      { path: "/apply", expected: "Stage 4" },
      { path: "/documents", expected: "Stage 5" },
      { path: "/review", expected: "Stage 6" },
      { path: "/follow-up", expected: "Stage 7" },
    ];

    for (const r of routes) {
      await act(async () => {
        root.render(
          <MemoryRouter initialEntries={[r.path]}>
            <App />
          </MemoryRouter>
        );
      });
      await act(async () => {
        await vi.dynamicImportSettled();
      });
      expect(container.textContent).toContain(r.expected);
      expect(container.querySelector('[role="progressbar"]')).toBeTruthy();

      await act(async () => {
        root.unmount();
      });
      root = createRoot(container);
    }

    // Verify locked future steps are disabled without prerequisites on /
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
    const nav = container.querySelector("nav");
    expect(nav).toBeTruthy();
    const stepsToggle = Array.from(nav!.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Steps")
    );
    await act(async () => {
      stepsToggle?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    const disabledSteps = nav!.querySelectorAll('button[aria-disabled="true"]');
    expect(disabledSteps.length).toBe(6); // Steps 2..7 locked until Step 1 completes
  });
});
