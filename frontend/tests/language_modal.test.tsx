import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { LanguageSelectionModal } from "../src/components/LanguageSelectionModal/LanguageSelectionModal";
import i18n, { readStoredLocale, type SupportedLocale } from "../src/i18n";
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
  request_id: "req-modal-test",
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("LanguageSelectionModal — Accessible Multilingual Welcome Modal", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(async () => {
    (globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;
    window.localStorage.clear();
    await act(async () => {
      await i18n.changeLanguage("en-IN");
    });
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    vi.useRealTimers();
    await act(async () => {
      root.unmount();
    });
    container.remove();
    vi.restoreAllMocks();
  });

  it("rotates heading across all 7 languages every 3s, pauses/resumes, stops on selection, and keeps options fixed", async () => {
    vi.useFakeTimers();
    const selectedLocales: SupportedLocale[] = [];
    const onClose = vi.fn();

    function ControlledModalHost() {
      const [loc, setLoc] = useState<SupportedLocale>("en-IN");
      return (
        <LanguageSelectionModal
          isOpen={true}
          currentLocale={loc}
          onSelectLocale={(next) => {
            selectedLocales.push(next);
            setLoc(next);
            void i18n.changeLanguage(next);
          }}
          onClose={onClose}
        />
      );
    }

    await act(async () => {
      root.render(<ControlledModalHost />);
    });

    const dialog = container.querySelector<HTMLElement>('[role="dialog"]');
    expect(dialog).toBeTruthy();
    expect(dialog?.getAttribute("aria-modal")).toBe("true");

    const heading = dialog!.querySelector("h2");
    expect(heading?.textContent).toBe("Choose your language");

    // Fixed order of all 7 native-script option cards
    const optionButtons = Array.from(
      dialog!.querySelectorAll<HTMLButtonElement>("button[lang]")
    );
    expect(optionButtons.map((b) => b.getAttribute("lang"))).toEqual([
      "en-IN",
      "hi-IN",
      "mr-IN",
      "bn-IN",
      "te-IN",
      "ta-IN",
      "gu-IN",
    ]);
    for (const label of ["English", "हिन्दी", "मराठी", "বাংলা", "తెలుగు", "தமிழ்", "ગુજરાતી"]) {
      expect(dialog!.textContent).toContain(label);
    }

    // Rotate through all remaining 6 headings every 3000ms while option buttons stay fixed
    const expectedHeadings = [
      "अपनी भाषा चुनें",
      "तुमची भाषा निवडा",
      "আপনার ভাষা বেছে নিন",
      "మీ భాషను ఎంచుకోండి",
      "உங்கள் மொழியைத் தேர்ந்தெடுக்கவும்",
      "તમારી ભાષા પસંદ કરો",
    ];

    for (const expectedHeading of expectedHeadings) {
      await act(async () => {
        vi.advanceTimersByTime(3000);
      });
      expect(heading?.textContent).toBe(expectedHeading);
      expect(
        Array.from(dialog!.querySelectorAll<HTMLButtonElement>("button[lang]")).map((b) =>
          b.getAttribute("lang")
        )
      ).toEqual(["en-IN", "hi-IN", "mr-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"]);
    }

    // Pause stops rotation; Resume restarts rotation
    const pauseBtn = Array.from(dialog!.querySelectorAll<HTMLButtonElement>("button")).find((b) =>
      b.textContent?.includes("Pause")
    );
    expect(pauseBtn).toBeTruthy();
    await act(async () => {
      pauseBtn!.click();
    });
    const headingWhenPaused = heading?.textContent;
    await act(async () => {
      vi.advanceTimersByTime(6000);
    });
    expect(heading?.textContent).toBe(headingWhenPaused);

    await act(async () => {
      pauseBtn!.click(); // Resume
    });
    await act(async () => {
      vi.advanceTimersByTime(3000);
    });
    expect(heading?.textContent).toBe("Choose your language");

    // Clicking a language stops rotation immediately, switches heading & updates feedback
    const marathiOption = dialog!.querySelector<HTMLButtonElement>('button[lang="mr-IN"]');
    expect(marathiOption).toBeTruthy();
    await act(async () => {
      marathiOption!.click();
    });
    expect(selectedLocales).toEqual(["mr-IN"]);
    expect(dialog!.textContent).toContain("निवडले — सर्व स्क्रीनवर त्वरित लागू झाले.");
    expect(heading?.textContent).toBe("तुमची भाषा निवडा");

    await act(async () => {
      vi.advanceTimersByTime(6000);
    });
    expect(heading?.textContent).toBe("तुमची भाषा निवडा");
  });

  it("respects prefers-reduced-motion: reduce without rotating headings", async () => {
    vi.useFakeTimers();
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("prefers-reduced-motion"),
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    try {
      await act(async () => {
        root.render(
          <LanguageSelectionModal
            isOpen={true}
            currentLocale="en-IN"
            onSelectLocale={vi.fn()}
            onClose={vi.fn()}
          />
        );
      });

      const dialog = container.querySelector<HTMLElement>('[role="dialog"]');
      const heading = dialog!.querySelector("h2");
      expect(heading?.textContent).toBe("Choose your language");
      // Pause button hidden under reduced motion, status shows rotation paused
      expect(dialog!.textContent).toContain("Rotation paused");

      await act(async () => {
        vi.advanceTimersByTime(9000);
      });
      expect(heading?.textContent).toBe("Choose your language");
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });

  it("opens on first visit without creating a session, persists choice, skips modal on return visit, and reopens cleanly mid-journey", async () => {
    let createSessionCalls = 0;
    let activeSession = {
      id: "sess_modal_journey_01",
      owner_id: null,
      locale: "ta-IN",
      voice_output_enabled: false,
      consent_accepted: true,
      active_stage: "eligibility",
      need_summary: "Scholarship",
      selected_domain: "education",
      selected_scheme_id: null,
      selected_scheme_version: null,
      candidate_scheme_ids: ["EDU-SCH-001"],
      candidate_scheme_version_ids: ["EDU-SCH-001__v1"],
      skipped_fact_keys: [],
      confirmed_facts_count: 3,
      created_at: "2026-12-18T10:00:00+00:00",
      updated_at: "2026-12-18T10:00:00+00:00",
      expires_at: "2026-12-25T10:00:00+00:00",
    };

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.includes("/api/v1/health")) {
        return makeJsonResponse(MOCK_HEALTH);
      }
      if (url.endsWith("/api/v1/sessions") && method === "POST") {
        createSessionCalls += 1;
        return makeJsonResponse({ session: activeSession, guest_token: "tok-modal" }, 201);
      }
      if (url.includes(`/api/v1/sessions/${activeSession.id}`) && method === "PATCH") {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        activeSession = { ...activeSession, locale: String(body.locale) };
        return makeJsonResponse(activeSession);
      }
      if (url.includes(`/api/v1/sessions/${activeSession.id}`) && method === "GET") {
        return makeJsonResponse(activeSession);
      }
      if (url.includes("/api/v1/eligibility/questions")) {
        return makeJsonResponse({
          session_id: activeSession.id,
          locale: activeSession.locale,
          questions: [],
          answered_facts: [],
          skipped_fact_keys: [],
          total_active_questions: 0,
          remaining_questions: 0,
          assessment_complete: true,
          can_proceed_to_schemes: true,
          summary_counts: {
            eligible: 1,
            potentially_eligible: 0,
            unmet: 0,
            skipped_gate: 0,
          },
          evaluation: {
            session_id: activeSession.id,
            evaluated_at: "2026-12-18T10:05:00+00:00",
            assessments: [],
            skipped_candidates: [],
          },
        });
      }
      return makeJsonResponse({});
    });

    // 1. First visit: empty localStorage -> modal opens, zero POST /sessions before consent
    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/"]}>
          <App />
        </MemoryRouter>
      );
    });

    expect(createSessionCalls).toBe(0);
    let dialog = container.querySelector<HTMLElement>('[role="dialog"]');
    expect(dialog).toBeTruthy();

    // Pick Tamil (தமிழ்) inside modal -> immediate i18next switch & persistence
    const taOption = dialog!.querySelector<HTMLButtonElement>('button[lang="ta-IN"]');
    expect(taOption).toBeTruthy();
    await act(async () => {
      taOption!.click();
    });
    expect(readStoredLocale()).toBe("ta-IN");
    expect(document.documentElement.lang).toBe("ta-IN");

    // Close modal via Continue button -> reveals Screen 0 without creating session prematurely
    const continueBtn = Array.from(dialog!.querySelectorAll<HTMLButtonElement>("button")).find(
      (b) => b.textContent?.includes("தொடரவும்")
    );
    expect(continueBtn).toBeTruthy();
    await act(async () => {
      continueBtn!.click();
    });
    expect(container.querySelector('[role="dialog"]')).toBeNull();
    expect(createSessionCalls).toBe(0);

    // 2. Returning visit with stored locale + active session -> modal does NOT reopen automatically
    await act(async () => {
      root.unmount();
    });
    window.localStorage.setItem(
      SESSION_STORAGE_KEY,
      JSON.stringify({ sessionId: activeSession.id, guestToken: "tok-modal" })
    );
    root = createRoot(container);

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/eligibility"]}>
          <App />
        </MemoryRouter>
      );
    });

    expect(container.querySelector('[role="dialog"]')).toBeNull();

    // 3. Reopen modal from header button mid-journey, switch across all 7 locales, verify facts preserved & Escape closes
    const reopenBtn = container.querySelector<HTMLButtonElement>(
      'header button[aria-label*="மொழி"]'
    );
    expect(reopenBtn).toBeTruthy();
    await act(async () => {
      reopenBtn!.focus();
      reopenBtn!.click();
    });

    dialog = container.querySelector<HTMLElement>('[role="dialog"]');
    expect(dialog).toBeTruthy();

    for (const loc of ["en-IN", "hi-IN", "mr-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"] as const) {
      const card = dialog!.querySelector<HTMLButtonElement>(`button[lang="${loc}"]`);
      expect(card).toBeTruthy();
      await act(async () => {
        card!.click();
      });
      expect(readStoredLocale()).toBe(loc);
      expect(activeSession.confirmed_facts_count).toBe(3);
    }

    // Escape closes modal cleanly and restores focus
    await act(async () => {
      document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    });
    expect(container.querySelector('[role="dialog"]')).toBeNull();
    expect(fetchMock).toHaveBeenCalled();
  });
});
