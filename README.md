# JANSETU AI

**From Voice to Entitlements** — Multilingual, source-grounded citizen-to-entitlement guidance platform for Indian government schemes (PS28 — SRUJAN 2026 Hackathon, Team VARY).

## Architecture Overview

- **Frontend:** React, TypeScript (strict), Vite, Tailwind CSS, React Router, i18next (`mr-IN`, `hi-IN`, `en-IN`)
- **Backend:** Python, FastAPI, Pydantic
- **Database:** Firebase Cloud Firestore (NoSQL, deny-by-default client security rules; all reads/writes routed through FastAPI Admin SDK)
- **AI Integrations (reserved for subsequent prompts):** Sarvam AI (STT, TTS, Chat) and optional Gemini fallback

## Prerequisites

- Node.js 20+ and npm
- Python 3.11+
- Optional (for later prompts): Firebase CLI / Firestore Emulator, Sarvam API key

## Environment Setup

1. Copy `.env.example` to `.env` at the repository root and configure values as needed (no secrets are required for the foundational health check):

   ```powershell
   Copy-Item .env.example .env
   ```

2. Never commit `.env` or Firebase service account JSON files.

## Backend Setup & Run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Verify health endpoint:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

## Frontend Setup & Run

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in a browser. The foundation shell verifies `i18next` locale switching (`mr-IN`, `hi-IN`, `en-IN`) and calls `GET /api/v1/health`.

Run frontend typecheck, unit tests, and production build:

```powershell
cd frontend
npm run typecheck
npm test
npm run build
```

## Firebase & Cloud Firestore Setup

- `firebase.json`: Firestore rules, indexes, and local emulator configuration (`127.0.0.1:8088`, UI on `4000`).
- `firestore.rules`: Deny-by-default client rules (`allow read, write: if false;`). The frontend never talks directly to Firestore; all database reads/writes route through the FastAPI backend (`FirestoreRepository`) with server-side authorization checks (`AccessContext`).
- `firestore.indexes.json`: Compound index definitions (populated as queries are introduced).

### Connection Modes (FastAPI Lazy Initialization)

Configure one of the following in your local `.env` file (never commit `.env` or credential JSON files):

1. **Local Firestore Emulator (recommended for development & testing):**
   ```env
   FIREBASE_PROJECT_ID=demo-jansetu-ai
   FIRESTORE_EMULATOR_HOST=127.0.0.1:8088
   ```
   Start the emulator from the repo root:
   ```powershell
   firebase emulators:start --only firestore
   ```

2. **Local Service-Account Credentials (server-side only):**
   Download a Firebase Admin SDK service-account JSON file outside the repository (or ensure its filename matches `.gitignore` rules) and point to it in `.env`:
   ```env
   FIREBASE_PROJECT_ID=jansetu-ai-6bbcb
   GOOGLE_APPLICATION_CREDENTIALS=C:\path\to\service-account.json
   ```

3. **Application Default Credentials (ADC / deployed runtime):**
   ```env
   FIREBASE_PROJECT_ID=jansetu-ai-6bbcb
   ```
   Ensure `gcloud auth application-default login` (or your hosting runtime IAM service account) is active.

### Health & Emulator Smoke Verification

- `GET /api/v1/health` reports `dependencies.firestore_state` as `unconfigured`, `configured`, `connected`, or `unavailable` without exposing secrets or credential paths.
- Pass `?probe=true` (`GET /api/v1/health?probe=true`) to perform a read-only Firestore check without writing any documents.
- Run the Firestore Emulator CRUD smoke test (requires Firebase CLI and Java):
  ```powershell
  firebase emulators:exec --only firestore --project demo-jansetu-ai "backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests -v"
  ```

## Project Documentation

- Canonical specification and 25-prompt build plan: [context.md](context.md)
- Implementation progress tracker: [BUILD_STATUS.md](BUILD_STATUS.md)
