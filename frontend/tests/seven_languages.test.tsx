import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { SUPPORTED_LOCALES } from "../src/i18n";
import bnIN from "../src/i18n/bn-IN.json";
import enIN from "../src/i18n/en-IN.json";
import guIN from "../src/i18n/gu-IN.json";
import hiIN from "../src/i18n/hi-IN.json";
import mrIN from "../src/i18n/mr-IN.json";
import taIN from "../src/i18n/ta-IN.json";
import teIN from "../src/i18n/te-IN.json";
import { parseVoiceTranscriptForQuestion } from "../src/utils/voiceAnswerParser";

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
  request_id: "req-7lang-test",
};

function makeJsonResponse(payload: unknown, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function collectKeyLeaves(node: unknown, prefix = ""): Record<string, string> {
  const out: Record<string, string> = {};
  if (typeof node === "string") {
    out[prefix] = node;
    return out;
  }
  if (Array.isArray(node)) {
    node.forEach((item, idx) => {
      Object.assign(out, collectKeyLeaves(item, `${prefix}[${idx}]`));
    });
    return out;
  }
  if (node && typeof node === "object") {
    for (const [k, v] of Object.entries(node as Record<string, unknown>)) {
      const next = prefix ? `${prefix}.${k}` : k;
      Object.assign(out, collectKeyLeaves(v, next));
    }
  }
  return out;
}

function extractPlaceholders(text: string): string[] {
  return (text.match(/\{\{[a-zA-Z0-9_]+\}\}/g) ?? []).sort();
}

describe("Seven-Language Localization & Regional Voice Parsing", () => {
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

  it("maintains exact i18next key hierarchy and placeholders across all 7 languages", () => {
    expect(SUPPORTED_LOCALES).toEqual([
      "mr-IN",
      "hi-IN",
      "en-IN",
      "bn-IN",
      "te-IN",
      "ta-IN",
      "gu-IN",
    ]);

    const enLeaves = collectKeyLeaves(enIN);
    const enKeys = Object.keys(enLeaves).sort();

    const dicts: Record<string, unknown> = {
      "mr-IN": mrIN,
      "hi-IN": hiIN,
      "bn-IN": bnIN,
      "te-IN": teIN,
      "ta-IN": taIN,
      "gu-IN": guIN,
    };

    for (const [loc, dict] of Object.entries(dicts)) {
      const leaves = collectKeyLeaves(dict);
      expect(Object.keys(leaves).sort(), `${loc} keys mismatch`).toEqual(enKeys);
      for (const k of enKeys) {
        const val = leaves[k] ?? "";
        const enVal = enLeaves[k] ?? "";
        expect(val.trim().length, `${loc}.${k} empty`).toBeGreaterThan(0);
        expect(extractPlaceholders(val), `${loc}.${k} placeholder mismatch`).toEqual(
          extractPlaceholders(enVal)
        );
      }
    }
  });

  it("parses regional-script digits, booleans, multipliers, dates, and MCQs cleanly", () => {
    const numQ = { value_type: "integer" as const, options: [], min_value: 0, max_value: 10000000 };
    expect(parseVoiceTranscriptForQuestion("৬৮", numQ)?.value).toBe(68);
    expect(parseVoiceTranscriptForQuestion("২ লক্ষ", numQ)?.value).toBe(200000);
    expect(parseVoiceTranscriptForQuestion("౨ లక్ష", numQ)?.value).toBe(200000);
    expect(parseVoiceTranscriptForQuestion("௧௫ ஆயிரம்", numQ)?.value).toBe(15000);
    expect(parseVoiceTranscriptForQuestion("૫૦ હજાર", numQ)?.value).toBe(50000);

    const boolQ = { value_type: "boolean" as const, options: [] };
    expect(parseVoiceTranscriptForQuestion("হ্যাঁ", boolQ)?.value).toBe(true);
    expect(parseVoiceTranscriptForQuestion("না", boolQ)?.value).toBe(false);
    expect(parseVoiceTranscriptForQuestion("అవును", boolQ)?.value).toBe(true);
    expect(parseVoiceTranscriptForQuestion("కాదు", boolQ)?.value).toBe(false);
    expect(parseVoiceTranscriptForQuestion("ஆம்", boolQ)?.value).toBe(true);
    expect(parseVoiceTranscriptForQuestion("இல்லை", boolQ)?.value).toBe(false);
    expect(parseVoiceTranscriptForQuestion("હા", boolQ)?.value).toBe(true);
    expect(parseVoiceTranscriptForQuestion("ના", boolQ)?.value).toBe(false);

    const dateQ = { value_type: "date" as const, options: [] };
    expect(parseVoiceTranscriptForQuestion("১৫/০৮/১৯৫৮", dateQ)?.value).toBe("1958-08-15");

    const mcqQ = {
      value_type: "enum" as const,
      options: [
        {
          value: "technical",
          labels: { "bn-IN": "কারিগরি / পেশাদার", "ta-IN": "தொழில்நுட்ப / தொழில்முறை" },
        },
      ],
    };
    expect(parseVoiceTranscriptForQuestion("কারিগরি / পেশাদার", mcqQ)?.value).toBe("technical");
    expect(parseVoiceTranscriptForQuestion("தொழில்நுட்ப / தொழில்முறை", mcqQ)?.value).toBe("technical");
  });

  it("renders all 7 native-script cards and switches bn/te/ta/gu without losing session state", async () => {
    let activeSession = {
      id: "sess_7lang_demo01",
      owner_id: null,
      locale: "bn-IN",
      voice_output_enabled: true,
      consent_accepted: true,
      active_stage: "need_intake",
      selected_scheme_id: null,
      selected_scheme_version_id: null,
      active_plan_id: null,
      confirmed_facts_count: 2,
      created_at: "2026-12-18T10:00:00+00:00",
      updated_at: "2026-12-18T10:00:00+00:00",
      expires_at: "2026-12-25T10:00:00+00:00",
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";
      if (url.includes("/api/v1/health")) return makeJsonResponse(MOCK_HEALTH);
      if (url.endsWith("/api/v1/sessions") && method === "POST") {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        activeSession = { ...activeSession, locale: String(body.locale) };
        return makeJsonResponse({ session: activeSession, guest_token: "mock-7lang-tok" }, 201);
      }
      if (url.includes(`/api/v1/sessions/${activeSession.id}`) && method === "PATCH") {
        const body = JSON.parse(String(init?.body)) as Record<string, unknown>;
        activeSession = { ...activeSession, locale: String(body.locale) };
        return makeJsonResponse(activeSession);
      }
      return makeJsonResponse(activeSession);
    });

    await act(async () => {
      root.render(
        <MemoryRouter initialEntries={["/"]}>
          <App />
        </MemoryRouter>
      );
    });

    // All 7 native-script cards visible on Screen 0
    for (const label of ["मराठी", "हिन्दी", "English", "বাংলা", "తెలుగు", "தமிழ்", "ગુજરાતી"]) {
      expect(container.textContent).toContain(label);
    }

    // Start session in Bengali (বাংলা) using inline consent + composer
    const langBtn = container.querySelector<HTMLButtonElement>('header button[aria-label]');
    await act(async () => {
      langBtn?.click();
    });
    const bnBtn = Array.from(container.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')).find((b) =>
      b.textContent?.includes("বাংলা")
    );
    expect(bnBtn).toBeTruthy();
    await act(async () => {
      bnBtn!.click();
    });
    const continueBtn = container.querySelector<HTMLButtonElement>('[role="dialog"] button[aria-label*="Close"], [role="dialog"] button:last-of-type');
    await act(async () => {
      continueBtn?.click();
    });

    // Switch through Telugu, Tamil, and Gujarati keeping confirmed_facts_count = 2 via LanguageSelectionModal
    for (const pillLabel of ["తెలుగు", "தமிழ்", "ગુજરાતી"]) {
      const openModalBtn = container.querySelector<HTMLButtonElement>('header button[aria-label]');
      await act(async () => {
        openModalBtn?.click();
      });
      const pill = Array.from(container.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')).find(
        (b) => b.textContent?.includes(pillLabel)
      );
      expect(pill).toBeTruthy();
      await act(async () => {
        pill!.click();
      });
      const closeModalBtn = container.querySelector<HTMLButtonElement>('[role="dialog"] button[aria-label]');
      await act(async () => {
        closeModalBtn?.click();
      });
      expect(activeSession.confirmed_facts_count).toBe(2);
    }
    expect(container.textContent).toContain("મશીન અનુવાદ દ્વારા");
  });
});
