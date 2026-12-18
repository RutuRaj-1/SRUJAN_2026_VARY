# JANSETU AI

**From Voice to Entitlements** — Multilingual, source-grounded citizen-to-entitlement intelligence platform for Indian government welfare, energy, finance, education, and women-empowerment schemes (SRUJAN 2026 Hackathon — Problem Statement PS28).

JANSETU AI goes beyond keyword scheme search. It combines multilingual voice/text intake (`mr-IN`, `hi-IN`, `en-IN`), deterministic tri-state eligibility rules (`PASS` / `FAIL` / `UNKNOWN`), conditional document-group readiness checks, cross-service prerequisite certificate resolution (e.g., Aaple Sarkar, UIDAI/NPCI, Udyam, NSP OTR, ICDS MCP), and step-by-step official portal guidance while strictly preserving official verification and privacy boundaries.

---

## Current Project Status

Tracking the 25-prompt incremental architecture in [BUILD_STATUS.md](BUILD_STATUS.md): **10 / 25 prompts completed**.

- **Foundation & Architecture (Prompts 01–03):** React/TypeScript/Vite/Tailwind/i18next shell, FastAPI `/api/v1/health`, lazy Firebase Admin SDK initialization (Emulator / Service Account / ADC), `FirestoreRepository` with server-side `AccessContext` authorization boundaries, deny-by-default `firestore.rules`, 14 compound indexes in `firestore.indexes.json`, strict Pydantic & TypeScript schemas, and synthetic-fixture isolation guards.
- **Controlled Data Pipeline & Governance (Prompts 04–05):** Allowlist/`robots.txt`/rate-limit/CAPTCHA-respecting `app/ingestion/` pipeline (`HTTPX`, BeautifulSoup, `pypdf`), field-level `FieldEvidence` provenance, `DRAFT`-only extraction, canonical ID deduplication, human-reviewer state machine (`DRAFT` → `REVIEWED_DISCOVERY` → `WORKFLOW_READY` / `STALE` / `ARCHIVED`), transactional idempotent Firestore import with immutable published versions, atomic `audit` records, and freshness/conflict anomaly detection.
- **Curated 5-Domain Knowledge Base (Prompts 06–10):** **100 unique curated `DRAFT` schemes** (20 per domain across Maharashtra + Central Government programmes) and **10 detailed `DRAFT` end-to-end application workflows** (2 per domain), summarized in [data/CATALOGUE_REPORT.md](data/CATALOGUE_REPORT.md).
- **Upcoming Increments (Prompts 11–25):** Multi-screen citizen UI (Screens 0–7), deterministic eligibility & dependency resolution APIs, Sarvam AI voice/chat & optional Gemini fallback, OCR readiness checks, E2E verification, and release readiness.

---

## Architecture & Tech Stack

- **Frontend (`frontend/`):** React, TypeScript (`strict`), Vite, Tailwind CSS, React Router, `i18next` (`mr-IN`, `hi-IN`, `en-IN`)
- **Backend (`backend/`):** Python, FastAPI, Pydantic v2, HTTPX, BeautifulSoup4, `pypdf`, `firebase-admin`
- **Database (`firebase.json`, `firestore.rules`, `firestore.indexes.json`):** Firebase Cloud Firestore (NoSQL)
  - Client SDK direct reads/writes are blocked (`allow read, write: if false;`).
  - All persistence passes through FastAPI (`FirestoreRepository` + `ValidatedFirestoreStore`) under server-side role/session checks.
- **AI Integrations (server-side only; scheduled in upcoming prompts):** Sarvam AI (STT, TTS, Chat) and optional Gemini fallback.

### Eight-Screen Citizen Journey (Target Architecture)

| Screen | Stage | Core Responsibility |
|---|---|---|
| **Screen 0** | Language & Accessibility | Native script selection (`मराठी`, `हिन्दी`, `English`), audio sample & accessibility preferences |
| **Screen 1** | Need Intake & Discovery | Voice/text problem intake, editable transcript, intent extraction, candidate scheme shortlist |
| **Screen 2** | Adaptive Eligibility | Minimal distinguishing questions + optional document checks with `PASS` / `FAIL` / `UNKNOWN` rule traces |
| **Screen 3** | Scheme Details | Grounded benefits, income/category/domicile criteria, fresh vs. renewal terms, compatibility restrictions, official links |
| **Screen 4** | Application Copilot | Ordered step cards, official portal new-tab handoff (`noopener noreferrer`), progress persistence |
| **Screen 5** | Prerequisite Resolution | Missing/expired document branching to real issuance/renewal services (e.g., Aaple Sarkar, UIDAI, Udyam) |
| **Screen 6** | Pre-Submission Review | Fact/document checklist readiness review (never misrepresented as government approval) |
| **Screen 7** | Submission & Tracking | Official channel guidance, self-reported submission reference (`SUBMISSION_REPORTED`), status reminders |

---

## Repository Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (health, upcoming citizen/catalogue routes)
│   │   ├── ingestion/      # Fetcher, HTML/PDF extractors, normalizer, validator, publisher
│   │   ├── repositories/   # Lazy Firebase Admin client, FirestoreRepository, ValidatedFirestoreStore
│   │   ├── schemas/        # Strict Pydantic v2 models (catalogue, rules, documents, session, integrity)
│   │   ├── security/       # AccessContext, identifier checks, authorization boundaries
│   │   ├── services/       # Eligibility, dependency resolver, AI/OCR service slots
│   │   ├── config.py       # Settings loader (env-based; never hardcodes credentials)
│   │   └── main.py         # FastAPI entry point & CORS configuration
│   ├── tests/
│   │   ├── unit/           # Unit tests (schemas, rules, repository, ingestion, publishing, 5-domain data)
│   │   └── integration/    # API health checks & Firestore Emulator CRUD tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── accessibility/  # Accessibility helpers
│   │   ├── api/            # Typed backend client
│   │   ├── components/     # Shared UI modules
│   │   ├── hooks/          # React hooks
│   │   ├── i18n/           # Static locale dictionaries (mr-IN, hi-IN, en-IN)
│   │   ├── pages/          # Module directories for planned Screens 0–7
│   │   ├── state/          # Session & workflow state modules
│   │   └── types/          # Strict TypeScript mirrors of backend schemas
│   └── tests/              # Vitest unit & health-check tests
├── data/
│   ├── drafts/             # Unapproved DRAFT scheme records by domain (never auto-published)
│   ├── reviewed/           # Human-reviewed records eligible for Firestore import
│   ├── workflows/          # End-to-end DRAFT workflow bundles (rules, questions, docs, steps)
│   ├── document_services/  # Prerequisite certificate/seeding/registration service definitions
│   ├── fixtures/           # Synthetic test data (strictly blocked from production catalogue)
│   ├── sources/manifest.json
│   ├── CATALOGUE_REPORT.md
│   └── catalogue_report.json
├── scripts/
│   ├── validate_catalogue.py         # Manifest, schema, URL-policy & cross-domain dedup validator
│   ├── import_catalogue.py           # Dry-run & transactional Firestore import (--execute/--stats/--check-freshness)
│   └── generate_catalogue_report.py  # Generates data/CATALOGUE_REPORT.md & catalogue_report.json
├── firebase.json
├── firestore.rules
├── firestore.indexes.json
├── .env.example
├── BUILD_STATUS.md
└── context.md
```

---

## Security & Secret Hygiene

> **Never commit `.env`, API keys, service-account JSONs, or private credentials.**

- `.gitignore` excludes `.env`, `.env.local`, `.env.*.local`, `*.pem`, `*.key`, `*serviceAccount*.json`, `*firebase-adminsdk*.json`, and `*credentials*.json`.
- Keep `SARVAM_API_KEY`, `GEMINI_API_KEY`, and `GOOGLE_APPLICATION_CREDENTIALS` **strictly on the server side**; never prefix secret keys with `VITE_` or place them inside `frontend/`.
- `/api/v1/health` exposes only safe state labels (`unconfigured`, `configured`, `connected`, `unavailable`) and never leaks secret keys, tokens, or filesystem credential paths.
- Citizen safety boundaries: JANSETU AI never collects banking PINs, passwords, or OTPs, never guarantees loan or benefit sanction, and never bypasses authentication or CAPTCHAs on official portals.

---

## Prerequisites

- **Node.js** 20+ and **npm**
- **Python** 3.11+ (tested on Python 3.14)
- **Firebase CLI** + **Java (JRE/JDK)** for running the local Firestore Emulator

---

## Local Setup & Run

### 1. Environment Variables

Copy the example environment file at the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env` locally with non-committed values or placeholders appropriate for your environment:

| Variable | Scope | Example / Notes |
|---|---|---|
| `APP_ENV`, `LOG_LEVEL`, `DEMO_MODE` | Backend | `development`, `INFO`, `true` |
| `FRONTEND_ORIGINS` | Backend | `http://localhost:5173,http://127.0.0.1:5173` |
| `FIREBASE_PROJECT_ID` | Backend | `demo-jansetu-ai` for emulator, or `<your-firebase-project-id>` |
| `FIRESTORE_EMULATOR_HOST` | Backend | `127.0.0.1:8088` when using the local emulator |
| `GOOGLE_APPLICATION_CREDENTIALS` | Backend | `<path-to-service-account.json>` (outside repo; leave blank for emulator/ADC) |
| `SARVAM_API_KEY`, `GEMINI_API_KEY` | Backend | Optional server-side API keys (`<your-api-key>`); reserved for AI prompts |
| `VITE_API_BASE_URL`, `VITE_DEFAULT_LOCALE` | Frontend | Public values only (`http://localhost:8000`, `mr-IN`) |

### 2. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Verify API connectivity and dependency state:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
# Optional read-only Firestore probe (performs zero writes):
Invoke-RestMethod "http://127.0.0.1:8000/api/v1/health?probe=true"
```

### 3. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in a browser to verify i18n locale switching (`mr-IN`, `hi-IN`, `en-IN`) and live `/api/v1/health` connectivity.

---

## Firebase Cloud Firestore Setup

`firebase.json` configures the local Firestore Emulator on `127.0.0.1:8088` (Emulator UI on `4000`) to avoid port conflicts. Client access in `firestore.rules` is denied by default (`allow read, write: if false;`).

FastAPI supports three lazy-initialized connection modes:

1. **Local Firestore Emulator (recommended for development & testing):**
   Set in `.env`:
   ```env
   FIREBASE_PROJECT_ID=demo-jansetu-ai
   FIRESTORE_EMULATOR_HOST=127.0.0.1:8088
   ```
   Start the emulator from the repo root:
   ```powershell
   firebase emulators:start --only firestore
   ```

2. **Local Service-Account Credentials (server-side only):**
   Store your Firebase Admin SDK private JSON outside version control and configure:
   ```env
   FIREBASE_PROJECT_ID=<your-firebase-project-id>
   GOOGLE_APPLICATION_CREDENTIALS=<absolute-path-to-service-account.json>
   ```

3. **Application Default Credentials (ADC / cloud runtime):**
   ```env
   FIREBASE_PROJECT_ID=<your-firebase-project-id>
   ```
   Authenticate via `gcloud auth application-default login` or attach an IAM runtime service account. Never run test scripts or dummy writes against production Firestore.

---

## Scheme Catalogue, Validation & Emulator Import Pipeline

All 5 domains currently contain **20 curated `DRAFT` schemes each (100 unique total)** plus **2 detailed `DRAFT` workflow bundles per domain (10 total)**. None are auto-published (`REVIEWED_DISCOVERY=0`, `WORKFLOW_READY=0`) until explicit human reviewer approval and live source verification.

Run catalogue validation and dry-run checks from the repository root:

```powershell
# 1. Validate manifest allowlists, schemas, cross-domain uniqueness & synthetic isolation
backend\.venv\Scripts\python.exe scripts\validate_catalogue.py

# 2. Preview Firestore import plan without writing any records
backend\.venv\Scripts\python.exe scripts\import_catalogue.py --dry-run

# 3. Regenerate consolidated catalogue status report (data/CATALOGUE_REPORT.md & JSON)
backend\.venv\Scripts\python.exe scripts\generate_catalogue_report.py
```

Execute transactional import, stats inspection, and freshness/conflict audit safely against the **Firestore Emulator**:

```powershell
firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe scripts\import_catalogue.py --execute --stats --check-freshness"
```

Optional flags for `scripts/import_catalogue.py`: `--role <citizen|editor|reviewer|admin|system>`, `--operator-id <id>`, `--domain <domain_slug>`, `--json`.

---

## Running Tests & Quality Checks

### Backend Suite (inside Firestore Emulator)

Runs unit tests, API health checks, schema/rule validation, ingestion/publishing workflow tests, 5-domain catalogue verification, and real Firestore Emulator CRUD smoke tests:

```powershell
firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests -v"
```

### Frontend Typecheck, Tests & Production Build

```powershell
cd frontend
npm run typecheck
npm test
npm run build
```

---

## Documentation Index

- Canonical specification & 25-prompt roadmap: [context.md](context.md)
- Detailed prompt completion & verification log: [BUILD_STATUS.md](BUILD_STATUS.md)
- Consolidated 5-domain catalogue & workflow report: [data/CATALOGUE_REPORT.md](data/CATALOGUE_REPORT.md)
