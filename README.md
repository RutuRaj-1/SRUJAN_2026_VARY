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
| **Software Implementation (`Prompts 01–25`)** | **25 / 25 Complete** | Full React/TS/Tailwind UI (Screens 0–7), FastAPI API v1 (`/api/v1/*`), Firestore repository/security boundary, Sarvam STT/TTS/LLM, Gemini fallback, rule/doc/graph/planner/orchestrator engines, and security/E2E verification. See [BUILD_STATUS.md](BUILD_STATUS.md). |
| **Controlled Emulator Demo Readiness** | **Ready** | Isolated emulator demonstration via `scripts/seed_e2e_emulator.py` & `scripts/run_e2e_emulator.ps1` + live Sarvam AI & Gemini keys configured in local gitignored `.env`. |
| **Production Catalogue & Public Release** | **Gated (`0` Published)** | `100` unique `DRAFT` schemes (`20` × 5 domains) + `10` workflow bundles validated; human reviewer sign-off, live verification of 33 inaccessible/gated portals, and production cloud secrets remain release blockers. See [RELEASE_READINESS.md](RELEASE_READINESS.md). |

---

## Architecture & Tech Stack

- **Frontend (`frontend/`):** React 19, TypeScript (`strict`), Vite 6 (route-level `React.lazy` code splitting + per-locale `manualChunks`), Tailwind CSS v4 (Civic Azure theme with `Noto Sans` regional typography), React Router, `i18next` (`mr-IN`, `hi-IN`, `en-IN`, `bn-IN`, `te-IN`, `ta-IN`, `gu-IN`), Playwright E2E, Vitest.
- **Backend (`backend/`):** Python 3.11+ (tested on 3.14), FastAPI, Pydantic v2, HTTPX (async + `SafeHttpFetcher`), BeautifulSoup4, `pypdf`, `firebase-admin`, Uvicorn, Pytest.
- **Database (`firebase.json`, `firestore.rules`, `firestore.indexes.json`):** Firebase Cloud Firestore (NoSQL), 21 collections, 14 compound indexes, deny-by-default client rules, FastAPI-enforced session Bearer token ownership & RBAC (`AccessContext`).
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
- **Runtime & CORS:** `APP_ENV=development`, `DEMO_MODE=true`, `DEFAULT_LOCALE=mr-IN`, `VOICE_ENABLED=true`, `OCR_ENABLED=false`, `FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`
- **Firestore (Emulator Mode):** `FIREBASE_PROJECT_ID=demo-jansetu-ai`, `FIRESTORE_EMULATOR_HOST=127.0.0.1:8088`
- **AI Credentials (Server-Only):** `LLM_PROVIDER=sarvam`, `SARVAM_API_KEY=<your-sarvam-key>`, optional `GEMINI_API_KEY=<your-gemini-key>`
- **Frontend Public Config Only:** `VITE_API_BASE_URL=http://localhost:8000`, `VITE_DEFAULT_LOCALE=mr-IN`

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

## Running & Demonstration Walkthrough (Isolated Emulator Demo)

### Option A: Automated Full End-to-End Demo & Playwright Verification

Runs Firestore Emulator (`demo-jansetu-ai`), seeds 40 isolated `e2e_*` demonstration records (never modifying production), launches Uvicorn + optimized Vite bundle, runs both E2E journeys in Chromium (including mid-session switching across regional scripts), and cleans up fixtures automatically:

```powershell
firebase emulators:exec --only firestore --project demo-jansetu-ai "powershell -ExecutionPolicy Bypass -File scripts\run_e2e_emulator.ps1"
```

### Option B: Interactive Browser Walkthrough

1. Start Firestore Emulator and seed isolated demo journeys (`e2e_pension_shravan` & `e2e_edu_shahu`):
   ```powershell
   firebase emulators:start --only firestore --project demo-jansetu-ai
   ```
   In another terminal (with `FIRESTORE_EMULATOR_HOST=127.0.0.1:8088`):
   ```powershell
   $env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8088"
   backend\.venv\Scripts\python.exe scripts\seed_e2e_emulator.py --seed
   ```
2. Start FastAPI backend & Vite dev server:
   ```powershell
   # Terminal 1
   cd backend; .\.venv\Scripts\uvicorn app.main:app --reload --port 8000

   # Terminal 2
   cd frontend; npm run dev
   ```
3. Open `http://localhost:5173`:
   - **Journey 1 (Marathi `mr-IN` Senior Citizen Pension):** Select `मराठी` → search senior pension on `/need` → confirm age (`68`) & income (`15000`) on `/eligibility` → inspect verified source/details & select on `/schemes` → view prerequisite blocker on `/apply` → resolve Tahsildar Income Certificate (`आपले सरकार उत्पन्न दाखला सेवा`) on `/documents` → return cleanly to `/apply` with unblocked tasks → review & record masked submission on `/review` → inspect `CITIZEN-REPORTED` timeline & switch to `English` mid-session on `/follow-up`.
   - **Journey 2 (English `en-IN` Student Scholarship):** Search scholarship → trigger `FAIL` at `950000` income & correct answer to `450000` to unlock adaptive `Technical` stream question → select scholarship → satisfy alternative document (`Maharashtra Ration Card`) on `/documents` → query grounded Stage Copilot drawer → confirm mandatory task, submit, log self-reported correction, and verify session deletion (`Clear & Start New Session`).

---

## Catalogue Validation, Review & Transactional Publishing

All `100` curated schemes currently reside in `data/drafts/` (`DRAFT` state) until independent human verification:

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

# 5. Execute transactional import ONLY after promoting genuinely approved bundles to data/reviewed/
firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe scripts\import_catalogue.py --execute --stats --check-freshness --role reviewer --operator-id <reviewer-id>"
```

---

## Production Deployment Configuration

1. **Firebase Cloud Firestore Security Rules & Indexes:**
   - Deploy `firestore.rules` (strictly `allow read, write: if false;` for direct clients) and `firestore.indexes.json` (`14` compound indexes) via Firebase CLI (`firebase deploy --only firestore`).
   - Do **not** commit service-account JSON keys. On Cloud Run / GKE / managed VMs, prefer attached **Application Default Credentials (ADC)** with least-privilege Firestore IAM roles and `FIREBASE_PROJECT_ID` set; or mount an external secret at `GOOGLE_APPLICATION_CREDENTIALS`.
2. **Backend Container (`backend/Dockerfile`):**
   - Configure server-only secrets from `.env.production.example` (`APP_ENV=production`, `DEMO_MODE=false`, `HTTPS` `FRONTEND_ORIGINS`, `SARVAM_API_KEY`, optional `GEMINI_API_KEY`).
   - Expose port `8000` behind TLS termination (`--proxy-headers`); built-in `HEALTHCHECK` probes `GET /api/v1/health`. Swagger UI (`/docs`) disables automatically when `APP_ENV=production`.
3. **Frontend Hosting (`vercel.json` & `frontend/.env.production.example`):**
   - Set `VITE_API_BASE_URL` to your HTTPS backend origin and `VITE_DEFAULT_LOCALE=mr-IN`.
   - `vercel.json` configures SPA routing (`/(.*) -> /index.html`) and strict security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy: microphone=(self)`).

---

## Running All Verification Suites

```powershell
# Complete Backend + Firestore Emulator + Live AI/Speech + Security/Privacy Audit (80 tests)
$env:RUN_LIVE_AI_TESTS='1'; $env:RUN_LIVE_SARVAM_TESTS='1'
firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests -s -v"

# Frontend Typecheck, Vitest Unit/UI Suite & Optimized Production Build
cd frontend; npm run typecheck; npm test; npm run build

# Playwright End-to-End Journeys (2 full citizen workflows across all 8 screens)
firebase emulators:exec --only firestore --project demo-jansetu-ai "powershell -ExecutionPolicy Bypass -File scripts\run_e2e_emulator.ps1"
```

---

## Documentation Index

- Complete architecture & project specification: [Project.md](Project.md)
- Canonical requirements & 25-prompt roadmap: [context.md](context.md)
- Tactile Modern Brutalism UI specification: [Design.md](Design.md)
- Final observed test metrics & benchmarks: [FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md)
- Catalogue coverage, NFR audit & release gates: [RELEASE_READINESS.md](RELEASE_READINESS.md)
- Catalogue statistics, URL probe & human review checklist: [data/CATALOGUE_REPORT.md](data/CATALOGUE_REPORT.md), [data/SOURCE_VERIFICATION_REPORT.md](data/SOURCE_VERIFICATION_REPORT.md), [data/HUMAN_REVIEW_CHECKLIST.md](data/HUMAN_REVIEW_CHECKLIST.md)
- Prompt-by-prompt build log: [BUILD_STATUS.md](BUILD_STATUS.md)
