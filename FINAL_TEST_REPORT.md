# JANSETU AI — Final Test Report

**Verified At (UTC):** 2026-12-18T13:27:36Z  
**Environment:** Windows + Python 3.14 (`backend/.venv`) + Node.js/Vite 6.4.6 + Firebase Firestore Emulator (`demo-jansetu-ai`, `127.0.0.1:8088`) + Chromium (`playwright-core`)  
**Rule:** Every count, timing, and status below comes directly from observed post-edit test runs. No results are extrapolated or fabricated.

---

## 1. Automated Verification Summary

| Suite | Command | Outcome | Scope & Notes |
|---|---|---|---|
| **Backend Complete Suite (Unit + Emulator + Live AI + Security Audit)** | `firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests -s -v"` (with `RUN_LIVE_AI_TESTS=1`, `RUN_LIVE_SARVAM_TESTS=1`) | **76 passed, 0 failed (`19.01s`)** | Unit tests (config, schemas, indexes, ingestion, publishing, deterministic rules, questionnaire, shortlist, scheme details, document checks, dependency graph, planner, orchestrator, readiness/status events, speech, 5×20 domain catalogues), Firestore Emulator integration tests, live 3-locale Sarvam STT/TTS round-trip, live Sarvam/Gemini multilingual extraction & grounded orchestrator, and security/privacy audit. |
| **Frontend Typecheck** | `npm run typecheck` (`tsc -b --noEmit`) | **PASSED (0 errors)** | Strict TypeScript validation across `frontend/src/`. |
| **Frontend Unit & UI Integration Suite** | `npm test` (`vitest run`) | **13 files, 18 passed (`2.92s`)** | Covers `App` routes & 3-locale switcher, guest session flow, `VoiceRecorder`/`AudioPlayer` permission fallback, Screen 1–7 components & confirmation gates, `StageAssistantPanel`, and safe external links. |
| **Frontend Production Bundle** | `npm run build` (`tsc -b && vite build`) | **PASSED (`1.00s`, 0 warnings)** | Route-level `React.lazy` code splitting + Vite `manualChunks`; largest JS chunk `408.25 kB` (`117.20 kB` gzip). |
| **Playwright End-to-End Suite (All 8 Screens + FastAPI + Firestore Emulator)** | `firebase emulators:exec --only firestore --project demo-jansetu-ai "powershell -ExecutionPolicy Bypass -File scripts\run_e2e_emulator.ps1"` | **2 passed, 0 failed (`19.4s`)** | Real Chromium browser driving production `vite preview` proxied to Uvicorn FastAPI + Firestore Emulator (`32` isolated `e2e_*` fixtures cleaned up automatically). |
| **Catalogue Schema, Manifest & Dry-Run Audit** | `validate_catalogue.py` & `import_catalogue.py --dry-run` | **PASSED (`100` valid `DRAFT`, `0` errors)** | `100` manifest sources, `100` distinct `DRAFT` schemes across 5 domains, `10` validated workflow bundles, `0` duplicates, `0` synthetic violations, `0` unapproved writes planned. |
| **Live Source Snapshot Probe (`SafeHttpFetcher`)** | `scripts/verify_live_sources.py` | **COMPLETED (`80` pending records / `49` unique URLs)** | `47` records `REACHABLE_HTTP_200`, `4` `BLOCKED_POLICY_OR_ACCESS` (`robots.txt`/CAPTCHA respected without bypass), `29` `INACCESSIBLE_OR_NETWORK_ERROR` (SSL/DNS/timeout). |

---

## 2. Playwright End-to-End Journey Coverage

1. **Journey 1 — Senior Citizen Pension (`8.0s`, Marathi `mr-IN` start, `0` page errors):**
   - Verified `/` responsive mobile drawer (`375×812`) & consent/session creation (`mr-IN`).
   - Verified `/need` retrieval shows verified pension candidate (`e2e_pension_shravan`) while strictly hiding unreviewed `E2E HIDDEN UNREVIEWED DRAFT PENSION`.
   - Answered adaptive income (`15000`) & age (`68`) rules on `/eligibility` → inspected & closed details drawer on `/schemes` cleanly → selected scheme.
   - Observed missing Income Certificate prerequisite blocking `/apply` → routed to `/documents` → confirmed Income Certificate via `आपले सरकार उत्पन्न दाखला सेवा` (`100%`) → returned to `/apply` where planner recomputed & unblocked steps cleanly.
   - Confirmed preparation tasks manually → verified `READY TO SUBMIT` on `/review` → recorded masked submission (`123456789012` stored/displayed as `XXXX-XXXX-9012` only) → reloaded `/follow-up` confirming persistence & `CITIZEN-REPORTED` badge → switched UI cleanly to `English`.
2. **Journey 2 — Student Scholarship (`10.3s`, English `en-IN` start, `0` page errors):**
   - Triggered deterministic short-circuit `FAIL` (`e2e_income = 950000`) → corrected answer to `450000` (`Correct Answer`), unlocking adaptive `e2e_stream` (`Technical` radio) + skipping `e2e_age` (`I Don't Know`).
   - Satisfied residency group via alternative document (`Maharashtra Ration Card`) on `/documents` → queried grounded `StageAssistantPanel` (`POST /api/v1/conversation/message`) → completed mandatory step on `/apply` → confirmed submission on `/review` → appended self-reported correction status (`MHA***8877`, `COR***6655`) on `/follow-up` → purged session (`DELETE /api/v1/sessions/{id}`) cleanly back to `/`.

---

## 3. Measured Performance Benchmarks (Observed — Not Extrapolated)

### Frontend Build & Initial Load
- Initial Chromium load (`http://127.0.0.1:4173/` → `<h1>` visible): **`422 ms`** (measured inside E2E Journey 1)
- Vite Bundle Sizes (`npm run build`):
  - `index-*.js`: `408.25 kB` (`117.20 kB` gzip)
  - `vendor-react-*.js`: `51.68 kB` (`18.16 kB` gzip)
  - `vendor-i18n-*.js`: `49.40 kB` (`15.36 kB` gzip)
  - Lazy route bundles: `6.94 kB` (`LanguageSelectPage`) to `31.80 kB` (`SchemeDetailPage`); CSS `30.89 kB` (`6.45 kB` gzip)

### FastAPI + Firestore Emulator API Latency (`test_security_privacy_audit.py`)
- `GET /api/v1/health`: **`26.64 ms`**
- `POST /api/v1/sessions`: **`10.57 ms`**
- `POST /api/v1/discovery/search` (deterministic fallback): **`16.29 ms`**
- `POST /api/v1/eligibility/evaluate`: **`26.57 ms`**
- `POST /api/v1/plans/generate` (transactional): **`89.34 ms`**
- `POST /api/v1/application/submission` (transactional + masking): **`149.43 ms`**

### Live External AI & Speech Latencies (Direct Async Server Probes)
- Sarvam LLM (`sarvam-105b`, Marathi intent extraction): **`820.0 ms`**
- Sarvam TTS (`bulbul:v4-flash`, Marathi audio synthesis): **`752.5 ms`** (`116,468` bytes WAV)
- Sarvam STT (`saaras:v4`, Marathi WAV round-trip): **`741.9 ms`**
- Gemini LLM (`gemini-2.5-flash`, Hindi intent extraction): **`4222.0 ms`**
