import { describe, expect, it, vi, afterEach } from "vitest";
import { fetchHealth } from "../src/api/health";

describe("fetchHealth", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("parses valid /api/v1/health response", async () => {
    const mockPayload = {
      status: "ok" as const,
      service: "JANSETU AI",
      version: "0.1.0",
      environment: "development",
      default_locale: "mr-IN",
      supported_locales: ["mr-IN", "hi-IN", "en-IN", "bn-IN", "te-IN", "ta-IN", "gu-IN"],
      demo_mode: true,
      dependencies: {
        firestore_configured: false,
        firestore_emulator: false,
        firestore_connected: false,
        firestore_state: "unconfigured",
        firestore_auth_mode: "none",
        sarvam_configured: false,
        gemini_configured: false,
      },
      timestamp_utc: "2026-12-18T00:00:00+00:00",
      request_id: "test-req-1",
    };

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify(mockPayload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );

    const result = await fetchHealth();
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/health\?probe=true$/),
      expect.objectContaining({ method: "GET" })
    );
    expect(result.status).toBe("ok");
    expect(result.default_locale).toBe("mr-IN");
  });

  it("throws when backend returns non-OK status", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response("Service Unavailable", { status: 503 })
    );

    await expect(fetchHealth()).rejects.toThrow("Health check failed with status 503");
  });
});
