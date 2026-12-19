<div align="center">

# JANSETU AI

### *From Spoken Need to Actionable Government Service — Don't Just Discover Benefits. Access Them.*

**SRUJAN 2026 — Problem Statement PS28 · Team VARY (`SRJ-0054`)**

<p>
  <img src="https://img.shields.io/badge/React-19-075A92?style=for-the-badge&logo=react&logoColor=white" alt="React 19" />
  <img src="https://img.shields.io/badge/TypeScript-Strict-1B365D?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Tailwind_CSS-v4-0D6862?style=for-the-badge&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/Vite-PWA-075A92?style=for-the-badge&logo=vite&logoColor=white" alt="Vite PWA" />
  <img src="https://img.shields.io/badge/FastAPI-Python_3.11+-0D6862?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Firebase-Cloud_Firestore-1B365D?style=for-the-badge&logo=firebase&logoColor=white" alt="Firebase Cloud Firestore" />
  <img src="https://img.shields.io/badge/Sarvam_AI-STT%20%7C%20TTS%20%7C%20LLM-075A92?style=for-the-badge" alt="Sarvam AI" />
  <img src="https://img.shields.io/badge/Google_Gemini-2.5_Flash-1B365D?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini 2.5 Flash" />
</p>

<p>
  <img src="https://img.shields.io/badge/Languages-7_Indian_Locales-0D6862?style=flat-square" alt="7 Languages" />
  <img src="https://img.shields.io/badge/Catalogue-100_Reviewed_Schemes-075A92?style=flat-square" alt="100 Schemes" />
  <img src="https://img.shields.io/badge/Workflows-10_End--to--End_Bundles-1B365D?style=flat-square" alt="10 Workflows" />
  <img src="https://img.shields.io/badge/Architecture-Zero--Hallucination_Deterministic_Rules-0D6862?style=flat-square" alt="Deterministic Engine" />
</p>

[**Launch Live HTTPS PWA Preview**](https://busy-fields-modules-conducted.trycloudflare.com) · [**Technical Architecture (`Project.md`)**](Project.md) · [**Design System (`Design.md`)**](Design.md) · [**Test & Security Reports (`FINAL_TEST_REPORT.md`)**](FINAL_TEST_REPORT.md)

</div>

---

## Live PWA Access & Smartphone QR Onboarding

Scan the QR code below on **Android** or **iOS** or open the verified HTTPS preview directly in Chrome, Edge, or Safari to install **JANSETU AI** as a standalone mobile Progressive Web App (`Add to Home Screen` / `Install App`).

| Verified HTTPS Preview URL | Scan to Open on Smartphone |
| :--- | :---: |
| **Live Web & PWA Origin:**<br>[https://busy-fields-modules-conducted.trycloudflare.com](https://busy-fields-modules-conducted.trycloudflare.com)<br><br>**Android Installation (Chrome / Edge):**<br>Open the HTTPS link → tap **Install App** (or Browser Menu `⋮` → **Install app**).<br><br>**iOS Installation (Safari):**<br>Open the HTTPS link in Safari → tap **Share** (`□↑`) → **Add to Home Screen**. | <img src="data/qr/jansetu-pwa-qr.png" alt="JANSETU AI PWA QR Code" width="180" /> |

> **Privacy-Safe PWA Caching:** Only static application shell assets are precached by Workbox (`vite-plugin-pwa`). All `/api/*` requests—including citizen facts, conversation turns, voice audio, and uploaded documents—stay strictly `NetworkOnly` and are never cached offline.

---

## The Problem & Potential Impact in India

Across India, government welfare programmes exist at massive scale—yet **discovering a scheme name is not the same as accessing its benefits**. Research compiled in our project study ([Srujan_Team_VARY.pptx.pdf](Srujan_Team_VARY.pptx.pdf)) highlights the systemic gap JANSETU AI is built to close:

| National Scale Indicator | Observed Reality in India | How JANSETU AI Addresses It |
| :--- | :--- | :--- |
| **Linguistic & Digital Access** | `1,600+` languages and dialects; `910 million` active internet users, yet only **`11.4%`** access the internet for government services due to digital & language barriers. | **Voice-First across 7 Languages:** Citizens speak naturally in Marathi, Hindi, English, Bengali, Telugu, Tamil, or Gujarati without knowing scheme names or English forms. |
| **Service Fragmentation** | `14,000+` government services and `5,000+` schemes scattered across portals; citizens depend heavily on `5.01 lakh` CSCs. | **Single Guided 7-Stage Copilot:** Unifies discovery, eligibility screening, document gap resolution, and official portal preparation in one mobile-first flow. |
| **Direct Citizen Outflow** | `₹10–₹120` official CSC fees + `₹50+` travel per visit (plus risk of overcharging) and **`₹150+/day` in lost daily wages** for rural workers travelling to towns. | **Pre-Portal Readiness:** Resolves missing prerequisite certificates and disqualifying errors *before* the citizen visits a CSC or portal, reducing wasted trips. |
| **Unclaimed & Unspent Value** | **`₹73,241+ crore`** locked in unclaimed bank deposits, insurance, and mutual funds (early 2026); **`~₹1 lakh crore`** unspent in state SNA welfare accounts (Feb 2025). | **Actionable Entitlement Matching:** Converts passive awareness into completed, verified application plans with transparent document checklists. |
| **Digital Literacy & Grievances** | Nasscom Foundation Endline Study (`15` aspirational districts, `12` states): `23.9%` Novice digital proficiency (`28.1%` in agriculture). May 2026 grievance snapshot: `35%` dissatisfied (`4,822` of `13,799` cases) and `2,13,190` pending grievances. | **Zero-Jargon Explainability:** Deterministic `PASS` / `FAIL` / `UNKNOWN` rule checks, plain-language obstacle guidance, and grievance-channel visibility. |

### Market Positioning — Why JANSETU AI Stands Out

| Capability | National Discovery Portals (`myScheme`) | State Delivery Portals (`MahaDBT`) | **JANSETU AI** |
| :--- | :--- | :--- | :--- |
| **Primary Focus** | National scheme directory | State benefit disbursement | **End-to-end guided citizen readiness** |
| **Voice Assistance** | Hindi + English text/chat focus | Not established | **Dual-mode Voice Dictation & Voice Conversation across 7 Indian languages** |
| **Eligibility Logic** | Static profile questionnaire | Portal-specific rule checks | **Adaptive deduplicated questionnaire + deterministic Kleene K3 (`PASS`/`FAIL`/`UNKNOWN`) engine** |
| **Document Support** | Static list of required documents | Upload-time errors | **Conditional document groups + recursive prerequisite dependency graph** |
| **Application Journey** | External portal redirect | Direct portal submission | **Step-by-step version-locked roadmap, readiness review & follow-up timeline** |

---

## Website Showcase

### 1. Voice-First Conversational Workspace & 7-Language Onboarding

| Desktop Conversational Workspace (`1280×800`) | Mobile Workspace (`375×812`) | 7-Language Welcome Modal (`375×812`) |
| :---: | :---: | :---: |
| <img src="docs/screenshots/home-desktop.png" alt="JANSETU AI Desktop Workspace" width="460" /> | <img src="docs/screenshots/home-mobile.png" alt="JANSETU AI Mobile Workspace" width="210" /> | <img src="docs/screenshots/language-modal-mobile.png" alt="7-Language Welcome Modal" width="210" /> |

### 2. Grounded Discovery & Guided Profiling (`/eligibility`)

| Grounded Discovery & Playback (`375×812`) | Guided Eligibility Profiling — Desktop (`1280×800`) | Guided Eligibility Profiling — Mobile (`375×812`) |
| :---: | :---: | :---: |
| <img src="docs/screenshots/discovery-results-mobile.png" alt="Discovery Results with Voice Playback" width="210" /> | <img src="docs/screenshots/eligibility-desktop.png" alt="Guided Eligibility Desktop" width="460" /> | <img src="docs/screenshots/eligibility-mobile.png" alt="Guided Eligibility Mobile" width="210" /> |

### 3. Shortlist Comparison, Document Dependency Resolution & Application Guide

| Personalized Shortlist (`/schemes`) | Document Checklist & Dependency Graph (`/documents`) | Application Roadmap (`/apply`) |
| :---: | :---: | :---: |
| <img src="docs/screenshots/schemes-mobile.png" alt="Scheme Shortlist Mobile" width="230" /> | <img src="docs/screenshots/documents-mobile.png" alt="Document Dependency Resolution Mobile" width="230" /> | <img src="docs/screenshots/apply-mobile.png" alt="Application Roadmap Mobile" width="230" /> |

---

## Seven-Stage Citizen Journey

| Stage | Route | Screen Component | Core Capability |
| :--- | :--- | :--- | :--- |
| **Welcome** | Modal Overlay | `LanguageSelectionModal` | Rotating 7-language native-script selector (`English`, `हिन्दी`, `मराठी`, `বাংলা`, `తెలుగు`, `தமிழ்`, `ગુજરાતી`) with pause & reduced-motion support. |
| **Stage 1** | `/` & `/need` | `NeedIntakePage` | Unified voice-first workspace: inline privacy consent, **Dictate** & **Voice Talk** modes, persisted chat history, and grounded `SchemeCard` retrieval. |
| **Stage 2** | `/eligibility` | `EligibilityPage` | Guided profiling backed by a 47-key reusable question bank, selectable cards/dropdowns/numeric inputs, `Skip / I Don't Know`, answer editing, and live tri-state screening. |
| **Stage 3** | `/schemes` | `SchemeDetailPage` | Categorized shortlist (`Preliminary Match`, `Needs More Info`, `Criteria Not Met`), up to 3-scheme side-by-side comparison, `SourceStatus`, `EvidenceLink`, and spoken summaries. |
| **Stage 4** | `/apply` | `ApplicationGuidePage` | Ordered, version-locked `PlanDoc` / `PlanTaskDoc` checklist, prerequisite deep-links to `/documents`, and safe new-tab official portal handoffs (`noopener noreferrer`). |
| **Stage 5** | `/documents` | `DocumentResolutionPage` | Conditional document group evaluation, optional in-memory local upload extraction confirmation, and recursive `DependencyResolutionView` shortest-path ordering. |
| **Stage 6** | `/review` | `ReadinessReviewPage` | Consolidated pre-submission readiness gate (`ready` / `action_required` / `unable_to_assess`), masked acknowledgement references, and explicit submission confirmation. |
| **Stage 7** | `/follow-up` | `FollowUpPage` | Submission timestamp, masked reference tracking, official grievance channels, and citizen-reported status timeline clearly separated from official integrations. |

> **Multilingual Coverage Note:** `mr-IN`, `hi-IN`, and `en-IN` use full verified localization; `bn-IN`, `te-IN`, `ta-IN`, and `gu-IN` include complete localized UI and 7-language question enrichment with explicit in-app machine-translation notices awaiting native-speaker review. Canonical rule thresholds, INR limits, and official portal URLs never change across languages.

---

## Tech Stack & System Architecture

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│  CITIZEN CLIENT (Mobile-First Installable PWA)                               │
│  React 19 · TypeScript (Strict) · Vite 6 · Tailwind CSS v4 · i18next (7 loc) │
│  VoiceRecorder (Web Audio/MediaRecorder) · AudioPlayer · Civic Minimalism    │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │ HTTPS REST (/api/v1/*) + Bearer Token
                                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│  FASTAPI GATEWAY & DETERMINISTIC CORE (Python 3.11+ · Pydantic v2 · Uvicorn) │
│  ├── /sessions     Guest token ownership, locale/stage sync, cascade delete  │
│  ├── /speech       Sarvam AI STT (saaras:v4) & TTS (bulbul:v4-flash)         │
│  ├── /discovery    Sarvam-105b / Gemini 2.5 Flash intent + Firestore ranking │
│  ├── /eligibility  Kleene K3 AST Evaluator + 47-key Question Bank & Aliases  │
│  ├── /schemes      Shortlist ranking + verified SchemeDetails & EvidenceLink │
│  ├── /documents    Conditional doc-groups + DependencyGraph topological sort │
│  ├── /plans        Version-locked PlanDoc/PlanTaskDoc + optimistic revision  │
│  ├── /conversation GroundingService + stage-aware ConversationalOrchestrator │
│  └── /application  Pre-submission readiness + masked StatusEvent timeline    │
└───────────────────┬───────────────────────────────────────┬──────────────────┘
                    │ Firebase Admin SDK                    │ Server-Only Keys
                    ▼                                       ▼
┌────────────────────────────────────────┐  ┌──────────────────────────────────┐
│  FIREBASE CLOUD FIRESTORE (NoSQL)      │  │  AI & SPEECH PROVIDERS           │
│  · 22 collections · 15 compound indexes│  │  · Sarvam AI (Primary STT/TTS/LLM│
│  · Deny-by-default client rules        │  │  · Google Gemini 2.5 Flash (Fallb│
│  · Immutable reviewed scheme versions  │  │  · Never exposed to browser client │
└────────────────────────────────────────┘  └──────────────────────────────────┘
```

### Key Architectural & Safety Guarantees

1. **Zero-Hallucination Eligibility:** LLMs assist with multilingual intent extraction and explanations, while all eligibility outcomes (`PASS`, `FAIL`, `UNKNOWN`), document readiness, and task dependencies are computed deterministically in pure Python. Missing answers stay `UNKNOWN`—never rejected.
2. **Deny-by-Default Database Boundary:** `firestore.rules` enforces `allow read, write: if false;` on all direct client SDK access. Every read/write flows through FastAPI with constant-time SHA-256 session Bearer token verification (`AccessContext`).
3. **Ephemeral Media & PII Protection:** Voice recordings are processed strictly in memory (`persisted_recording=False`), unmasked 12-digit Aadhaar numbers and banking PIN/OTP patterns are rejected (`422`), and `DELETE /api/v1/sessions/{id}` cascades across all session-owned subcollections.
4. **Publication Gates:** Citizen-facing endpoints only surface `REVIEWED_DISCOVERY` and `WORKFLOW_READY` schemes—strictly excluding `DRAFT`, `STALE`, `ARCHIVED`, expired, and `is_synthetic=True` records.

---

## Complete Codebase Summary

```text
.
├── frontend/
│   ├── src/
│   │   ├── api/                 # Typed REST clients (session, speech, discovery, eligibility, schemes, documents, plans, conversation, application)
│   │   ├── components/
│   │   │   ├── ui/              # Button, Card, StatusBadge, ErrorBanner, LoadingState, PageHeader, CivicIcons, ConversationLayout
│   │   │   ├── layout/          # AppLayout (single-row header, 7-step horizontal nav, drawer menu)
│   │   │   ├── LanguageSelectionModal/  # Rotating 7-language native-script modal
│   │   │   ├── VoiceRecorder/   # Ephemeral microphone capture + editable transcript confirmation
│   │   │   ├── AudioPlayer/     # Sarvam TTS spoken playback controls
│   │   │   ├── QuestionCard/    # Selectable cards, dropdowns, boolean cards, numeric + INR preview
│   │   │   ├── SchemeCard/      # Shortlist cards, comparison modal, SourceStatus, EvidenceLink
│   │   │   ├── DocumentChecklist/       # Conditional doc groups + DependencyResolutionView graph
│   │   │   ├── TaskChecklist/   # Version-locked application roadmap checklist
│   │   │   ├── StageAssistant/  # Cross-stage grounded copilot drawer
│   │   │   └── pwa/             # Network banner, safe-update prompt, QR install guide
│   │   ├── pages/               # 8 lazy-loaded screens (NeedIntake, Eligibility, SchemeDetail, ApplicationGuide, DocumentResolution, ReadinessReview, FollowUp)
│   │   ├── i18n/                # Complete 7-locale dictionaries (en-IN, hi-IN, mr-IN, bn-IN, te-IN, ta-IN, gu-IN)
│   │   ├── state/               # SessionContext (guest session persistence, locale sync)
│   │   └── utils/               # Regional-script voiceAnswerParser, safeUrl external-link sanitizer
│   └── tests/                   # 16 Vitest UI/unit test suites (27 tests)
├── backend/
│   ├── app/
│   │   ├── api/v1/              # 10 FastAPI routers (health, sessions, speech, discovery, eligibility, schemes, documents, plans, conversation, application)
│   │   ├── services/            # question_bank, questionnaire, eligibility, retrieval, scheme_details, document_checks, dependency_graph, planner, orchestrator, grounding, speech, llm, application_readiness, session_service
│   │   ├── ingestion/           # SafeHttpFetcher (allowlist/robots/CAPTCHA guard), HTML/PDF extractors, normalizer, validator, publisher
│   │   ├── repositories/        # Lazy Firebase Admin SDK manager, FirestoreRepository, ValidatedFirestoreStore
│   │   ├── schemas/             # Strict Pydantic v2 contracts (ConfigDict(extra="forbid"))
│   │   ├── security/            # AccessContext, Bearer token verification, rate limiting, PII masking
│   │   ├── config.py            # Env-driven Settings with SecretStr isolation & fail-closed checks
│   │   └── main.py              # FastAPI app, CORS, X-Request-ID & security headers
│   └── tests/                   # Unit & emulator/live integration test suites
├── data/
│   ├── reviewed/                # 100 human-approved schemes (20 per domain: 90 REVIEWED_DISCOVERY + 10 WORKFLOW_READY)
│   ├── workflows/               # 10 complete end-to-end eligibility + document + step workflow bundles
│   ├── document_services/       # Verified prerequisite authorities (Aaple Sarkar, UIDAI, Udyam, NSP, ICDS)
│   ├── sources/manifest.json    # Official allowlisted government portal registry
│   ├── qr/                      # Verified HTTPS QR assets (jansetu-pwa-qr.png / .svg / .json)
│   └── fixtures/                # Strictly isolated synthetic test fixtures
├── docs/screenshots/            # Verified mobile & desktop application screenshots
├── scripts/                     # HTTPS preview lifecycle, catalogue validation/import, E2E runner & QR generator
└── e2e/                         # Playwright real-browser end-to-end test suite
```

### Curated 100-Scheme Catalogue Coverage

| Domain | Reviewed Schemes | Deep `WORKFLOW_READY` Workflows Included |
| :--- | :---: | :--- |
| **Social Welfare (`social_welfare`)** | 20 | Shravan Bal Seva Rajya Nivruttivetan Yojana, Sanjay Gandhi Niradhar Anudan Yojana |
| **Energy & EV (`energy_ev`)** | 20 | PM Surya Ghar: Muft Bijli Yojana, PM E-DRIVE Scheme |
| **Finance & Banking (`finance_banking`)** | 20 | Pradhan Mantri Jan Dhan Yojana (PMJDY), Pradhan Mantri MUDRA Yojana (PMMY) |
| **Education (`education`)** | 20 | MahaDBT Rajarshi Chhatrapati Shahu Maharaj Shikshan Shulkh Shishyavrutti, PM-USP Central Sector Scholarship |
| **Women Empowerment (`women_empowerment`)** | 20 | Mukhyamantri Majhi Ladki Bahin Yojana, Pradhan Mantri Matru Vandana Yojana (PMMVY 2.0) |
| **Total Verified Catalogue** | **100** | **10 Complete End-to-End Workflows + 90 Reviewed Discovery Schemes** |

---

## Local Setup & Execution

### Prerequisites

- **Node.js** 20+ and **npm**
- **Python** 3.11+ (tested on Python 3.14)
- **Firebase CLI** (`npm install -g firebase-tools`) + **Java JDK/JRE** (for local Firestore Emulator)

### 1. Environment Configuration (No Hardcoded Secrets)

Copy `.env.example` to `.env` in the repository root:

```powershell
Copy-Item .env.example .env
```

Set your local values in `.env`:

- **Firestore Emulator (Local Development):** `FIREBASE_PROJECT_ID=demo-jansetu-ai`, `FIRESTORE_EMULATOR_HOST=127.0.0.1:8088`, `DEMO_MODE=true`
- **Live Cloud Firestore (Production Runtime):** `FIREBASE_PROJECT_ID=jansetu-ai-6bbcb`, `GOOGLE_APPLICATION_CREDENTIALS=<path-to-service-account-json>`, `DEMO_MODE=false` (never set `FIRESTORE_EMULATOR_HOST`)
- **AI & Speech Providers (Server-Only):** `LLM_PROVIDER=sarvam`, `SARVAM_API_KEY=<your-sarvam-key>`, optional `GEMINI_API_KEY=<your-gemini-key>`
- **Frontend Public Config:** `VITE_API_BASE_URL=http://localhost:8000`, `VITE_DEFAULT_LOCALE=mr-IN`

> Never commit `.env`, service-account JSON keys, or place server API keys in `VITE_*` variables.

### 2. Install Dependencies

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Frontend
cd ..\frontend
npm install
```

### 3. Run Development Servers or HTTPS Smartphone Preview

```powershell
# Option A: Standard local development
cd backend; .\.venv\Scripts\uvicorn app.main:app --reload --port 8000
cd frontend; npm run dev

# Option B: Mobile-ready HTTPS preview with persistent Firestore Emulator & QR generation
powershell -ExecutionPolicy Bypass -File scripts\start_https_preview.ps1 -TunnelProvider auto -KeepAlive

# Rebuild app after edits while preserving the active HTTPS URL & emulator data
powershell -ExecutionPolicy Bypass -File scripts\rebuild_https_preview.ps1

# Stop preview servers cleanly
powershell -ExecutionPolicy Bypass -File scripts\stop_https_preview.ps1
```

### 4. Verification & Catalogue Scripts

```powershell
# Backend unit tests (isolated in-memory)
backend\.venv\Scripts\python.exe -m pytest -c backend\pyproject.toml backend\tests -v

# Frontend TypeScript check, Vitest suite & PWA production build
cd frontend; npm run typecheck; npx vitest run; npm run build

# Validate all 100 reviewed scheme bundles & dry-run Firestore import
backend\.venv\Scripts\python.exe scripts\validate_catalogue.py
backend\.venv\Scripts\python.exe scripts\import_catalogue.py --dry-run

# Full Playwright E2E suite in isolated Firestore Emulator
firebase emulators:exec --only firestore --project demo-jansetu-ai "powershell -ExecutionPolicy Bypass -File scripts\run_e2e_emulator.ps1"
```

## Team — VARY (`SRJ-0054`)

| Member | Role | Institution |
| :--- | :--- | :--- |
| **Ruturaj Bhome** | Team Leader | VIT, Pune |
| **Akhilesh Dhumal** | Developer | GHRCEM, Pune |
