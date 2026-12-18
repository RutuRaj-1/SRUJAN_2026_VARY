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

## Firebase Configuration

- `firebase.json`: Firestore rules, indexes, and local emulator configuration.
- `firestore.rules`: Deny-by-default client rules (`allow read, write: if false;`).
- `firestore.indexes.json`: Compound index definitions (populated as queries are introduced).

## Project Documentation

- Canonical specification and 25-prompt build plan: [context.md](context.md)
- Implementation progress tracker: [BUILD_STATUS.md](BUILD_STATUS.md)
