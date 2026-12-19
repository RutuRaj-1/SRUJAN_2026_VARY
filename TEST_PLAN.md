# TEST_PLAN.md — JANSETU AI Exhaustive Verification Plan

**Date:** 2026-12-19  
**Target System:** JANSETU AI (React + TypeScript + Vite PWA frontend; FastAPI + Pydantic backend; Firebase Cloud Firestore Emulator `demo-jansetu-ai` on `127.0.0.1:8088`; Sarvam AI STT/TTS/Chat & Gemini AI adapters)  
**Production Safety Policy:** Zero reads, writes, deletions, or probes against live Cloud Firestore (`jansetu-ai-6bbcb`). Automated test suites enforce `PYTEST_BLOCK_REAL_FIRESTORE_PROJECT=jansetu-ai-6bbcb` and fail-closed `FirestoreClientManager` emulator checks.

---

## 1. Scope & Objectives
- Verify every functional and non-functional requirement across `context.md`, `Project.md`, and `Design.md`.
- Validate all **100** locally reviewed schemes (`20` per domain × `5` domains) and all **10** `WORKFLOW_READY` multi-stage workflows end-to-end.
- Verify **7-language** localization (`en-IN`, `hi-IN`, `mr-IN`, `bn-IN`, `te-IN`, `ta-IN`, `gu-IN`) across UI rendering, i18next parity, voice answers, discovery, and session preservation.
- Verify security boundaries (BOLA, session scoping, prompt injection, magic-byte upload checks, XSS, CORS, fail-closed emulator isolation, zero credential exposure).
- Measure performance, Firestore read/write telemetry, and concurrent user load (`1`, `10`, `25`, `50`, `100` simulated users).
- Verify responsive UI/UX across **11 viewports** (`320×640` to `1920×1080`), enlarged `20px` font zoom, reduced motion, keyboard navigation, and PWA manifest/service worker behavior.

## 2. Test Environments
1. **Isolated Automated Backend Emulator:** Ephemeral `firebase emulators:exec --only firestore --project demo-jansetu-ai` (destroyed cleanly after run). Never uses `.emulator_data/`.
2. **Persistent Dev/Preview Emulator:** `.emulator_data/` (`--import` / `--export-on-exit`), populated strictly from local `data/reviewed/` (`100` schemes, `987` documents).
3. **Frontend Unit/UI Harness:** Vitest + React Testing Library + JSDOM (`npm run typecheck`, `npx vitest run`, `npm run build`).
4. **Browser E2E & Visual Audit:** Playwright Chromium against Vite `preview` (`4173`) + isolated Uvicorn (`8012`) + Firestore Emulator (`8088`).
5. **Bounded Live-Provider Verification:** `RUN_LIVE_AI_TESTS=1`, `RUN_LIVE_SARVAM_TESTS=1` (while `RUN_LIVE_FIRESTORE_TESTS=0`).

## 3. Exit Criteria & Classification Rules
- **PASS:** Executed and observed meeting all assertions without relaxed gates.
- **FAIL:** Observed defect; logged in `DEFECT_REGISTER.md`, fixed cleanly, and retested.
- **BLOCKED:** Cannot execute due to external binary/hardware/credential constraints (e.g., mismatched local `firefox-1509` / `webkit-2248` binaries, physical Android/iOS handset verification). Never falsely marked `PASS`.
