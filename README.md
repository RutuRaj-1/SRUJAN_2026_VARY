# JANSETU AI

**From Voice to Entitlements** — Multilingual, source-grounded citizen-to-entitlement intelligence platform for Indian government welfare, energy/EV, banking/finance, education, and women-empowerment schemes (SRUJAN 2026 — Problem Statement PS28).

JANSETU AI pairs multilingual voice and text interactions across **7 supported Indian languages** — **Marathi (`mr-IN`)**, **Hindi (`hi-IN`)**, **English (`en-IN`)**, **Bengali (`bn-IN`)**, **Telugu (`te-IN`)**, **Tamil (`ta-IN`)**, and **Gujarati (`gu-IN`)** — with a **deterministic policy engine** in FastAPI backed by **Firebase Cloud Firestore** (`allow read, write: if false;` on client SDKs):
> Note: `bn-IN`, `te-IN`, `ta-IN`, and `gu-IN` UI/scheme fallback text uses verified machine translations clearly labelled in-app as awaiting native-speaker review; canonical eligibility rules, INR figures, and official portal URLs remain invariant across all 7 languages.
- Adaptive candidate-deduplicating questionnaires with confirmed-fact reuse and explicit voice confirmation gates.
- Deterministic Kleene K3 tri-state eligibility evaluation (`PASS` / `FAIL` / `UNKNOWN`) separated from document readiness and LLM opinions.
- Conditional document-group verification & recursive prerequisite dependency graph resolution (e.g., Aaple Sarkar Income/Domicile, UIDAI, Udyam, NSP OTR, ICDS MCP).
- Version-locked application preparation roadmap (`PlanDoc`/`PlanTaskDoc`), safe new-tab official portal handoffs (`noopener noreferrer`), pre-submission readiness verification, and self-reported status timelines clearly separated from authorized government integrations.

---

## Project & Release Status

| Dimension | Status | Details |
|---|---|---|
| **Software Implementation (`Prompts 01–25` + Unified Voice-First UI)** | **Complete** | React/TS/Tailwind unified `/` & `/need` workspace, horizontal 7-step navigation (`Steps 1–7`), rotating 7-language welcome modal, dual Voice Dictation / Voice Conversation modes, FastAPI API v1 (`/api/v1/*`), Firestore repository/security boundary, Sarvam STT/TTS/LLM, Gemini fallback, rule/doc/graph/planner/orchestrator engines, and security/E2E verification. See [BUILD_STATUS.md](BUILD_STATUS.md). |
| **Live Cloud Firestore Connection** | **Connected (`jansetu-ai-6bbcb`)** | Live runtime uses `FIREBASE_PROJECT_ID=jansetu-ai-6bbcb` + server-side `GOOGLE_APPLICATION_CREDENTIALS` (`DEMO_MODE=false`, no `FIRESTORE_EMULATOR_HOST`) with fail-closed project-ID validation and deny-by-default rules (`allow read, write: if false;`). |
| **Automated Test & E2E Isolation** | **Isolated** | Unit, security/privacy, and Playwright E2E regression tests stay strictly isolated in memory or via local Firestore Emulator (`demo-jansetu-ai`) guarded by `backend/tests/conftest.py`. |
| **Published Live Catalogue (`jansetu-ai-6bbcb`)** | **Published (`100` / `100`)** | All `100` curated schemes (`90` `REVIEWED_DISCOVERY` + `10` `WORKFLOW_READY`, `20` per domain, `0` remaining `DRAFT`) promoted with human sign-off (`reviewer_human_owner`) into `data/reviewed/` and transactionally imported (`987` docs across `14` collections, `0` synthetic docs). CLI rules/indexes deploy (`401` needing `firebase login --reauth`) and Spark 50k/day read cap (`429`) remain open operational items in [RELEASE_READINESS.md](RELEASE_READINESS.md). |

---

## Architecture & Tech Stack

- **Frontend (`frontend/`):** React 19, TypeScript (`strict`), Vite 6 (route-level `React.lazy` code splitting + per-locale `manualChunks`, `vite-plugin-pwa` standalone PWA manifest, `#075A92` theme, static-only Workbox cache + `NetworkOnly` `/api/*` isolation, safe update & offline banners, verified-HTTPS QR generator via `qrcode`), Tailwind CSS v4 (Soft Civic Minimalism with `Noto Sans` regional typography across `320px–430px` smartphone & desktop viewports), React Router, `i18next` (`mr-IN`, `hi-IN`, `en-IN`, `bn-IN`, `te-IN`, `ta-IN`, `gu-IN`), Playwright E2E, Vitest.
- **Backend (`backend/`):** Python 3.11+ (tested on 3.14), FastAPI, Pydantic v2, HTTPX (async + `SafeHttpFetcher`), BeautifulSoup4, `pypdf`, `firebase-admin`, Uvicorn, Pytest.
- **Database (`firebase.json`, `firestore.rules`, `firestore.indexes.json`):** Firebase Cloud Firestore (NoSQL), 22 collections (including `conversation_turns`), 15 compound indexes, deny-by-default client rules, FastAPI-enforced session Bearer token ownership & RBAC (`AccessContext`).
- **AI & Speech Providers (Server-Only):**
  - **Sarvam AI:** `saaras:v4` (`/speech-to-text`), `bulbul:v4-flash` (`/text-to-speech`), `sarvam-105b` (`/v2/chat/completions`).
  - **Gemini (Optional/Fallback):** `gemini-2.5-flash` (`:generateContent`) structured reasoning fallback.
- **Complete Technical Overview:** See [Project.md](Project.md).

---

## Repository Layout

```text
.
├── backend/
│   ├── app/
│   │   ├── api/v1/         # health, sessions, speech, discovery, eligibility, schemes, documents, plans, conversation, application
│   │   ├── ingestion/      # SafeHttpFetcher (allowlist/robots/CAPTCHA), extractors, normalizer, validator, publisher
│   │   ├── repositories/   # Lazy Firebase Admin SDK client, FirestoreRepository, ValidatedFirestoreStore
│   │   ├── schemas/        # Strict Pydantic v2 contracts
│   │   ├── security/       # AccessContext, identifier checks, authorization boundaries
│   │   ├── services/       # Eligibility, questionnaire, retrieval, dependency graph, planner, orchestrator, grounding, speech, readiness
│   │   ├── config.py       # Env-driven Settings (server secrets isolated via SecretStr)
│   │   └── main.py         # FastAPI app, CORS allowlist, X-Request-ID & security headers
│   ├── tests/              # 80 unit, emulator CRUD, live AI/speech & security/privacy tests
│   ├── Dockerfile          # Non-root production container with /api/v1/health check
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/          # 8 lazy-loaded citizen screens (/ .. /follow-up)
│   │   ├── components/     # AppLayout, ConversationLayout, StageAssistantPanel, VoiceRecorder, AudioPlayer, SchemeCard, QuestionCard, DocumentChecklist, DependencyResolutionView, TaskChecklist, EvidenceLink, SourceStatus
│   │   ├── api/, state/, i18n/, types/, utils/
│   └── tests/              # 14 Vitest suites (21 tests)
├── data/
│   ├── drafts/             # 100 validated DRAFT schemes (20 per domain across 5 domains)
│   ├── reviewed/           # Human-approved records eligible for production Firestore import
│   ├── workflows/          # 10 curated end-to-end application workflow bundles
│   ├── document_services/  # Verified prerequisite services (Aaple Sarkar, UIDAI, Udyam, NSP, ICDS)
│   ├── fixtures/           # Synthetic validation fixtures (strictly isolated)
│   ├── sources/manifest.json
│   ├── CATALOGUE_REPORT.md
│   ├── SOURCE_VERIFICATION_REPORT.md
│   └── HUMAN_REVIEW_CHECKLIST.md
├── e2e/tests/journeys.spec.ts
├── scripts/                # validate_catalogue.py, import_catalogue.py, verify_live_sources.py, generate_catalogue_report.py, generate_review_checklist.py, seed_e2e_emulator.py, run_e2e_emulator.ps1
├── .env.example & .env.production.example
├── frontend/.env.production.example
├── vercel.json
├── Project.md
├── FINAL_TEST_REPORT.md
├── RELEASE_READINESS.md
└── BUILD_STATUS.md
```

---

## Prerequisites & Local Installation

- **Node.js** 20+ & **npm**
- **Python** 3.11+ (verified on Python 3.14)
- **Firebase CLI** (`npm install -g firebase-tools`) + **Java JDK/JRE** (for local Firestore Emulator)

### 1. Environment Setup (No Hardcoded Secrets)

Copy `.env.example` to `.env` in the repository root and configure values locally:

```powershell
Copy-Item .env.example .env
```

Key configuration variables:
- **Runtime & CORS:** `APP_ENV=development`, `DEMO_MODE=false`, `DEFAULT_LOCALE=mr-IN`, `VOICE_ENABLED=true`, `OCR_ENABLED=false`, `FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`
- **Firestore (Live Cloud Mode):** `FIREBASE_PROJECT_ID=jansetu-ai-6bbcb`, `GOOGLE_APPLICATION_CREDENTIALS=<path-to-local-service-account-json>` (never set `FIRESTORE_EMULATOR_HOST` in live runtime; fails closed on missing credentials, project-ID mismatch, or RPC failure)
- **AI Credentials (Server-Only):** `LLM_PROVIDER=sarvam`, `SARVAM_API_KEY=<your-sarvam-key>`, optional `GEMINI_API_KEY=<your-gemini-key>`
- **Frontend Public Config Only:** `VITE_API_BASE_URL=http://localhost:8000`, `VITE_PUBLIC_APP_URL=` (optional verified HTTPS URL for QR generation), `VITE_DEFAULT_LOCALE=mr-IN`

> Never commit `.env`, `.env.local`, service account JSONs, or put server keys in `VITE_*` variables. `.gitignore` blocks credential patterns automatically.

### 2. Backend Installation

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Frontend Installation

```powershell
cd frontend
npm install
```

---

## Running the Application (Live Cloud Firestore Runtime)

Start the FastAPI backend (reading live `.env` with `FIREBASE_PROJECT_ID=jansetu-ai-6bbcb`, `GOOGLE_APPLICATION_CREDENTIALS`, and `DEMO_MODE=false`) and Vite dev server:

```powershell
# Terminal 1 (Backend connected to live Cloud Firestore)
cd backend; .\.venv\Scripts\uvicorn app.main:app --reload --port 8000

# Terminal 2 (Frontend probing GET /api/v1/health?probe=true)
cd frontend; npm run dev
```

Verify live database connectivity safely (read-only probe, zero secret exposure):

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/health?probe=true"
```

## Temporary HTTPS Smartphone Testing Environment (Live Firestore or Isolated Emulator)

Use these dedicated scripts to test the installable PWA, microphone recording (`getUserMedia`), and QR onboarding on physical Android/iOS devices:

- **Default Live Mode (`jansetu-ai-6bbcb`):** Vite Production Preview (`127.0.0.1:4175` with same-origin `/api` proxy) → FastAPI (`127.0.0.1:8010`, `DEMO_MODE=false`) → **Live Cloud Firestore (`jansetu-ai-6bbcb`, `100` published schemes)** ← HTTPS Reverse Tunnel (`cloudflare` or `localhost.run` `ssh.exe` fallback).
- **Isolated Emulator Mode (`-IsolatedEmulator`):** Pass `-IsolatedEmulator` to isolate FastAPI against Firestore Emulator (`demo-jansetu-ai` on `127.0.0.1:8088`, `DEMO_MODE=true`, synthetic `e2e_*` fixtures).
- **Exact Windows PowerShell Commands:**
  ```powershell
  # 1. Start live-Firestore HTTPS preview + Vite preview + FastAPI + QR code
  powershell -ExecutionPolicy Bypass -File scripts\start_https_preview.ps1

  # 1b. Or start in isolated synthetic emulator mode (without touching live Firestore)
  powershell -ExecutionPolicy Bypass -File scripts\start_https_preview.ps1 -IsolatedEmulator

  # 2. Rebuild frontend/backend after laptop edits WITHOUT losing your installed tunnel URL
  powershell -ExecutionPolicy Bypass -File scripts\rebuild_https_preview.ps1

  # 3. Stop all preview processes cleanly (leaves ports 5173/8000 dev servers untouched)
  powershell -ExecutionPolicy Bypass -File scripts\stop_https_preview.ps1

  # 4. Restart cleanly from scratch (new ephemeral HTTPS URL + updated QR code)
  powershell -ExecutionPolicy Bypass -File scripts\stop_https_preview.ps1 ; powershell -ExecutionPolicy Bypass -File scripts\start_https_preview.ps1
  ```
- **How Laptop Code Changes Reflect in an Installed PWA:** Because `/sw.js` and `/index.html` are served with `Cache-Control: no-cache, no-store, must-revalidate` and VitePWA uses `registerType: "prompt"`, running `scripts\rebuild_https_preview.ps1` preserves your active `localhost.run` / Cloudflare URL; reopening or refreshing the installed smartphone PWA triggers the **Update App Safely** banner while preserving active guest session credentials and saved answers. *(Note: unauthenticated free `nokey@localhost.run` subdomains rotate periodically; register a free SSH key with `localhost.run` or use an authenticated tunnel for multi-hour sessions.)*

---

## Isolated Emulator Testing (Never Touches Live Firestore)

Automated regression and Playwright E2E suites remain strictly isolated via `FIRESTORE_EMULATOR_HOST` (`demo-jansetu-ai`) and `backend/tests/conftest.py`:

```powershell
firebase emulators:exec --only firestore --project demo-jansetu-ai "powershell -ExecutionPolicy Bypass -File scripts\run_e2e_emulator.ps1"
```

---

## Catalogue Validation, Review & Transactional Publishing

All `100` curated schemes have been promoted with human approval (`reviewer_human_owner`) into `data/reviewed/` (`90` `REVIEWED_DISCOVERY` + `10` `WORKFLOW_READY`, `0` remaining `DRAFT`) and published into live Cloud Firestore (`jansetu-ai-6bbcb`):

```powershell
# 1. Validate schemas, manifest allowlists, cross-domain uniqueness & synthetic isolation
backend\.venv\Scripts\python.exe scripts\validate_catalogue.py

# 2. Attempt polite, non-bypassing live HTTP verification on pending snapshot URLs
backend\.venv\Scripts\python.exe scripts\verify_live_sources.py

# 3. Preview planned Firestore writes (zero writes)
backend\.venv\Scripts\python.exe scripts\import_catalogue.py --dry-run

# 4. Regenerate human review checklist & consolidated report
backend\.venv\Scripts\python.exe scripts\generate_review_checklist.py
backend\.venv\Scripts\python.exe scripts\generate_catalogue_report.py

# 5. Execute idempotent transactional import into live Firestore (or emulator via firebase emulators:exec)
backend\.venv\Scripts\python.exe scripts\import_catalogue.py --execute --stats --check-freshness --role reviewer --operator-id reviewer_human_owner
```

---

## Production Deployment Configuration (HTTPS + PWA)

1. **Firebase Cloud Firestore & Firebase Hosting (`firebase.json` & `.firebaserc` -> `jansetu-ai-6bbcb`):**
   - `firebase.json` configures Firestore rules (`allow read, write: if false;`), `15` compound indexes (`firestore.indexes.json`), and Firebase Hosting (`frontend/dist`) with SPA rewrites, `no-cache, no-store` headers on `/sw.js`, `/registerSW.js`, and `/index.html`, `Permissions-Policy: microphone=(self)`, and `X-Frame-Options: DENY`.
   - Deploy rules/indexes (and optionally the built PWA once `VITE_API_BASE_URL` points to your live HTTPS backend):
     ```powershell
     firebase login --reauth
     firebase deploy --only firestore:rules,firestore:indexes --project jansetu-ai-6bbcb
     firebase deploy --only hosting --project jansetu-ai-6bbcb
     ```
   - Do **not** commit service-account JSON keys. On Cloud Run / GKE / managed VMs, prefer attached **Application Default Credentials (ADC)** with least-privilege Firestore IAM roles and `FIREBASE_PROJECT_ID` set; or mount an external secret at `GOOGLE_APPLICATION_CREDENTIALS`.
2. **Backend HTTPS Container (`backend/Dockerfile`):**
   - Configure server-only secrets from `.env.production.example` (`APP_ENV=production`, `DEMO_MODE=false`, explicit `https://` `FRONTEND_ORIGINS` — enforced fail-closed by `Settings`, `SARVAM_API_KEY`, optional `GEMINI_API_KEY`).
   - Expose port `8000` behind TLS termination (`--proxy-headers`); built-in `HEALTHCHECK` probes `GET /api/v1/health`. Swagger UI (`/docs`) disables automatically when `APP_ENV=production`.
3. **Frontend PWA Hosting (`vercel.json` / Firebase Hosting & `frontend/.env.production.example`):**
   - Set `VITE_API_BASE_URL` to your HTTPS backend origin, `VITE_PUBLIC_APP_URL` to your HTTPS frontend origin, and `VITE_DEFAULT_LOCALE=mr-IN`, then run `cd frontend; npm run build`.
   - `vercel.json` and `firebase.json` configure SPA routing (`/(.*) -> /index.html`), non-cached service-worker scripts (`/sw.js`, `/registerSW.js`), and strict security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy: microphone=(self)`).
4. **Smartphone QR Code Generation (Verified HTTPS Only):**
   ```powershell
   node scripts/generate_pwa_qr.mjs https://<your-verified-deployed-domain>
   ```

---

## Running All Verification Suites

```powershell
# Isolated Backend + Firestore Emulator Regression Suite (blocks live DB via conftest.py)
$env:RUN_LIVE_AI_TESTS='0'; $env:RUN_LIVE_SARVAM_TESTS='0'; $env:RUN_LIVE_FIRESTORE_TESTS='0'
firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests -v"

# Opt-In Live Cloud Firestore Connection, CRUD/Transaction & Session Smoke Test (cleans own test docs)
$env:RUN_LIVE_FIRESTORE_TESTS='1'
backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests\integration\test_live_firestore_smoke.py -s -v

# Frontend Typecheck, Vitest Unit/UI Suite & Optimized Production Build
cd frontend; npm run typecheck; npx vitest run; npm run build

# Playwright End-to-End Journeys (isolated in Firestore Emulator)
firebase emulators:exec --only firestore --project demo-jansetu-ai "powershell -ExecutionPolicy Bypass -File scripts\run_e2e_emulator.ps1"
```

---

## Documentation Index

- Complete architecture & project specification: [Project.md](Project.md)
- Canonical requirements & 25-prompt roadmap: [context.md](context.md)
- Tactile Modern Brutalism UI specification: [Design.md](Design.md)
- Final observed test metrics & benchmarks: [FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md)
- Exhaustive QA plan, test cases, RTM, defect register, regression, performance & security reports: [TEST_PLAN.md](TEST_PLAN.md), [TEST_CASES.md](TEST_CASES.md), [REQUIREMENTS_TRACEABILITY_MATRIX.md](REQUIREMENTS_TRACEABILITY_MATRIX.md), [DEFECT_REGISTER.md](DEFECT_REGISTER.md), [REGRESSION_REPORT.md](REGRESSION_REPORT.md), [PERFORMANCE_REPORT.md](PERFORMANCE_REPORT.md), [SECURITY_AUDIT.md](SECURITY_AUDIT.md)
- Catalogue coverage, NFR audit & release gates: [RELEASE_READINESS.md](RELEASE_READINESS.md)
- Catalogue statistics, URL probe & human review checklist: [data/CATALOGUE_REPORT.md](data/CATALOGUE_REPORT.md), [data/SOURCE_VERIFICATION_REPORT.md](data/SOURCE_VERIFICATION_REPORT.md), [data/HUMAN_REVIEW_CHECKLIST.md](data/HUMAN_REVIEW_CHECKLIST.md)
- Prompt-by-prompt build log: [BUILD_STATUS.md](BUILD_STATUS.md)
- Persistent emulator migration & Firestore read optimization audit: [FIRESTORE_USAGE_AUDIT.md](FIRESTORE_USAGE_AUDIT.md)
- Smartphone physical-device PWA testing checklist: [PHYSICAL_DEVICE_CHECKLIST.md](PHYSICAL_DEVICE_CHECKLIST.md)
