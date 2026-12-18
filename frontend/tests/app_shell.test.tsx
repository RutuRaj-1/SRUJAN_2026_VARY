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

describe("JANSETU AI Frontend Foundation Shell", () => {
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

  it("switches languages, validates consent, creates guest session, and preserves state on mid-journey locale change", async () => {
    let createdSession = {
      id: "sess_test1234567890",
      owner_id: null,
      locale: "en-IN",
      voice_output_enabled: true,
      consent_accepted: true,
      active_stage: "need_intake",
      selected_scheme_id: null,
      selected_scheme_version_id: null,
      active_plan_id: null,
      confirmed_facts_count: 3,
      created_at: "2026-12-18T10:00:00+00:00",
      updated_at: "2026-12-18T10:00:00+00:00",
      expires_at: "2026-12-25T10:00:00+00:00",
    };

    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input, init) => {
        const url = String(input);
        const method = init?.method ?? "GET";

        if (url.endsWith("/api/v1/health")) {
          return makeJsonResponse(MOCK_HEALTH);
        }
        if (url.endsWith("/api/v1/sessions") && method === "POST") {
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          createdSession = {
            ...createdSession,
            locale: String(body.locale) as "en-IN",
            voice_output_enabled: Boolean(body.voice_output_enabled),
            consent_accepted: Boolean(body.consent_accepted),
            active_stage: String(body.active_stage) as "need_intake",
          };
          return makeJsonResponse(
            { session: createdSession, guest_token: "mock-guest-token" },
            201
          );
        }
        if (url.includes(`/api/v1/sessions/${createdSession.id}`) && method === "PATCH") {
          const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
          createdSession = {
            ...createdSession,
            ...(body.locale ? { locale: String(body.locale) } : {}),
            ...(body.active_stage ? { active_stage: String(body.active_stage) } : {}),
          };
          return makeJsonResponse(createdSession, 200);
        }
        return makeJsonResponse({ detail: "Not found" }, 404);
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

    // Switch language to English via Screen 0 card
    const englishCard = Array.from(container.querySelectorAll("button")).find(
      (btn) => btn.textContent?.includes("English") && btn.textContent?.includes("EN")
    );
    expect(englishCard).toBeTruthy();

    await act(async () => {
      englishCard?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(document.documentElement.lang).toBe("en-IN");
    expect(window.localStorage.getItem(LOCALE_STORAGE_KEY)).toBe("en-IN");

    // Attempt to submit without consent -> Brutalist validation alert appears
    const form = container.querySelector("form");
    expect(form).toBeTruthy();
    await act(async () => {
      form?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "informational & privacy notice"
    );

    // Check consent & submit -> creates guest session & moves to Stage 1 Need Identification
    const checkboxes = container.querySelectorAll('input[type="checkbox"]');
    expect(checkboxes.length).toBe(2);
    await act(async () => {
      (checkboxes[0] as HTMLInputElement).click();
      (checkboxes[1] as HTMLInputElement).click();
    });
    await act(async () => {
      form?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });

    expect(window.localStorage.getItem(SESSION_STORAGE_KEY)).toContain("sess_test1234567890");
    expect(container.textContent).toContain("Stage 1");

    // Switch language to Hindi mid-journey -> calls PATCH with Bearer token & preserves facts/stage
    const hindiTopButton = Array.from(container.querySelectorAll("button")).find(
      (btn) => btn.textContent?.trim() === "हिन्दी"
    );
    await act(async () => {
      hindiTopButton?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    const patchCall = fetchSpy.mock.calls.find(
      ([u, opts]) => String(u).includes("PATCH") || opts?.method === "PATCH"
    );
    expect(patchCall).toBeTruthy();
    expect(
      (patchCall?.[1]?.headers as Record<string, string>)?.Authorization
    ).toBe("Bearer mock-guest-token");
    expect(container.textContent).toContain("3");
  });

  it("resumes same-browser session cleanly and clears invalid 403 credentials", async () => {
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: "sess_resumed_999", guestToken: "valid-token-999" })
    );

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/health")) {
        return makeJsonResponse(MOCK_HEALTH);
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

    expect(container.textContent).toContain("Welcome Back");
    expect(container.textContent).toContain("sess_resumed_999");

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
      if (String(input).endsWith("/api/v1/health")) {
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

  it("renders all 8 planned citizen routes and mobile drawer toggle accessibly", async () => {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(makeJsonResponse(MOCK_HEALTH));

    const routes = [
      { path: "/", expected: "Language Selection" },
      { path: "/need", expected: "Stage 1" },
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

    // Check responsive mobile menu drawer toggle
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
    const menuBtn = container.querySelector('button[aria-controls="mobile-nav-drawer"]');
    expect(menuBtn?.getAttribute("aria-expanded")).toBe("false");
    await act(async () => {
      menuBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(menuBtn?.getAttribute("aria-expanded")).toBe("true");
    expect(container.querySelector("#mobile-nav-drawer")).toBeTruthy();
  });
});
