# JANSETU AI — Complete Project Overview & Technical Architecture

> **"From Voice to Entitlements"**  
> **Problem Statement:** SRUJAN 2026 — PS28: AI-Based Multilingual Voice Assistant for Government Services  
> **Design System:** Civic Azure UI (`#075A92` primary, `#1B365D` navy text, `#0D6862` secondary/success teal, `#F5F9FC` canvas, `18px` responsive body root, `10px/12px/16px` crisp borders, `Space Grotesk`, `JetBrains Mono`, regional `Noto Sans`)

---

## 1. Executive Summary

**JANSETU AI** is a mobile-first, multilingual (**Marathi `mr-IN`**, **Hindi `hi-IN`**, **English `en-IN`**, **Bengali `bn-IN`**, **Telugu `te-IN`**, **Tamil `ta-IN`**, **Gujarati `gu-IN`**) conversational citizen copilot built for Indian welfare, energy/EV, financial-inclusion, education, and women-empowerment schemes (with initial depth across **Maharashtra** and **Central Government** programmes). Note: `bn-IN`, `te-IN`, `ta-IN`, and `gu-IN` UI/fallback scheme text uses verified-placeholder machine translation clearly labelled in-app as pending native-speaker review; canonical rules, rupee amounts, and official URLs remain untranslated and source-locked.

Rather than acting as a generic chatbot or passive scheme directory, JANSETU AI implements a **deterministic, source-grounded workflow engine** paired with server-side **Sarvam AI** (`saaras:v4` STT, `bulbul:v4-flash` TTS, `sarvam-105b` Chat) and **Gemini** (`gemini-2.5-flash` structured-output fallback) adapters:

1. Citizens speak or type an everyday problem without knowing scheme names.
2. Verified, reviewer-approved schemes are retrieved and matched cleanly (`DRAFT`, `STALE`, `ARCHIVED`, expired, and synthetic records are excluded).
3. An **adaptive questionnaire** deduplicates shared rules across candidates and preserves confirmed answers (`FactDoc`) while separating unconfirmed AI inferences from eligibility rules.
4. A **deterministic Kleene K3 tri-state rule engine** evaluates `PASS` / `FAIL` / `UNKNOWN` against `RuleExpression` ASTs (`AND`, `OR`, `NOT`, `EQ`, `NEQ`, `IN`, `NOT_IN`, `LT`, `LTE`, `GT`, `GTE`, `BETWEEN`) — never conflating missing facts with rejection or LLM output with eligibility.
5. **Document Readiness & Dependency Resolution** separates document possession from scheme eligibility, evaluates conditional/alternative document groups, and traverses directed `DependencyEdgeDoc` graphs (`REQUIRES`, `ISSUED_BY`, `CORRECTED_BY`) with cycle detection and topological ordering to resolve missing certificates (e.g., Aaple Sarkar Income/Domicile, UIDAI, Udyam, NSP OTR).
6. A **Personalized Application Planner** builds an ordered, version-linked roadmap in Cloud Firestore, supports safe new-tab official portal handoffs (`noopener noreferrer`) without scraping or autofilling external government forms, performs pre-submission readiness verification, and tracks citizen self-reported status separately from verified government status.

---

## 2. Core Product Differentiation

| Capability | Architectural Guarantee |
|---|---|
| **Need-to-Entitlement Discovery** | Multilingual intent extraction mapped onto verified catalogue tags, aliases, beneficiary types, and state/central jurisdiction scoring. |
| **Deterministic Tri-State Eligibility** | Pure Python evaluation (`services/eligibility.py`) enforcing numeric/date boundaries, unconfirmed-attribute rejection, and source freshness gates. |
| **Conditional Document Intelligence** | Evaluates `min_required` document groups, acceptable alternatives, `generated_during_application` exemptions, expiry alerts, and in-memory local extraction confirmation without storing uploads. |
| **Recursive Obstacle Dependency Graph** | Traverses missing-document prerequisites (`services/dependency_graph.py`), detects cycles, eliminates duplicate shared prerequisites, and scores shortest verified resolution paths. |
| **Version-Locked Application Copilot** | Persistent Firestore `PlanDoc` / `PlanTaskDoc` workflow with optimistic revision concurrency (`expected_revision`), `Idempotency-Key` support, and automatic recomputation on fact/document/scheme-version updates. |
| **Source-Grounded Stage Copilot** | Cross-stage assistant (`services/grounding.py` + `services/orchestrator.py`) strictly grounded in verified Firestore records, with prompt-injection refusal and citizen confirmation gates for all proposed actions. |
| **Truthful Provenance Boundaries** | Clearly distinguishes `CITIZEN-REPORTED` status events from `official_verified` integrations, marks unpublished fees/timelines/contacts explicitly, and never guarantees government approval or benefit payout. |

---

## 3. Unified Voice-First Interface & Seven-Step Citizen Journey

| Step / Surface | Route | Component | Purpose |
|---|---|---|---|
| **Welcome Modal** | Overlay on first visit / header trigger | `LanguageSelectionModal` | Rotating 7-language native-script chooser (`मराठी`, `हिन्दी`, `English`, `বাংলা`, `తెలుగు`, `தமிழ்`, `ગુજરાતી`) every 3s with pause/reduced-motion support, focus trap, and persistent locale selection. |
| **Step 1 (Root)** | `/` and `/need` | `NeedIntakePage` | Unified voice-first home & Need Identification workspace: inline privacy consent gate, dual voice modes (Voice Dictation & Voice Conversation), persisted conversation history with inline `SchemeCard`s, clarifying questions & next actions, plus About, 5 Domains, 7-Step Process, Voice Accessibility & Privacy sections. |
| **Step 2** | `/eligibility` | `EligibilityPage` | Adaptive deduplicated MCQ/boolean/numeric/date questionnaire, `"I don't know"` skip, answer correction, Sarvam spoken prompts with confirmation gate, and live `PASS`/`UNKNOWN`/`FAIL` counts. |
| **Step 3** | `/schemes` | `SchemeDetailPage` | Categorized shortlist (`eligible`, `potentially_eligible`, `unmet`), side-by-side comparison (up to 3 schemes), expandable verified detail panel with `SourceStatus` freshness, `EvidenceLink`, and selection persistence. |
| **Step 4** | `/apply` | `ApplicationGuidePage` | Ordered step-by-step preparation checklist (`TaskChecklist`), visual guidance cues, new-tab official portal handoff, prerequisite routing to `/documents`, and `/review` gate. |
| **Step 5** | `/documents` | `DocumentResolutionPage` | Conditional document group checklist (`DocumentChecklist`), optional in-memory local upload extraction confirmation, interactive prerequisite `DependencyResolutionView` graph, and shortest-path tasks. |
| **Step 6** | `/review` | `ReadinessReviewPage` | Consolidated readiness check (`ready` / `action_required` / `unable_to_assess`), corrective deep-links, reference masking preview, and explicit citizen submission confirmation. |
| **Step 7** | `/follow-up` | `FollowUpPage` | Submission timestamp, masked acknowledgement reference, `StatusEventDoc` timeline, published processing timelines/grievance channels, and citizen self-reported status/correction logging. |

Every stage is wrapped in `AppLayout` featuring a minimal top header (without any permanent sidebar), inline 7-language switcher + welcome modal trigger, live `/api/v1/health` status indicator, session deletion (`Clear & Start New Session`), horizontal seven-step navigation box with progression gates, and the `StageAssistantPanel` grounded copilot on Steps 2–7.

---

## 4. Technical Architecture & Module Map

```text
React 19 + TypeScript + Vite + Tailwind CSS + i18next (vercel.json SPA)
   │  HTTPS / Bearer Session Token / JSON + Ephemeral Audio Blobs
   ▼
FastAPI Gateway + Pydantic v2 + Security/CORS Middleware (backend/Dockerfile)
   ├── /api/v1/health        -> Dependency state probe (Firestore/Sarvam/Gemini)
   ├── /api/v1/sessions      -> Guest token auth, locale/stage sync, cascading delete
   ├── /api/v1/speech        -> Sarvam STT (saaras:v4) & TTS (bulbul:v4-flash)
   ├── /api/v1/discovery     -> LLMReasoningService + Firestore RetrievalService
   ├── /api/v1/eligibility   -> Kleene K3 Evaluator + Adaptive QuestionnaireService
   ├── /api/v1/schemes       -> ShortlistService + SchemeDetailsService
   ├── /api/v1/documents     -> DocumentReadinessService + DependencyResolutionService
   ├── /api/v1/plans         -> ApplicationPlannerService (revision/idempotent txns)
   ├── /api/v1/conversation  -> GroundingService + ConversationalOrchestratorService
   └── /api/v1/application   -> ApplicationReadinessService + StatusEvent timeline
   │  Firebase Admin SDK (Service Account / ADC / Emulator; deny-by-default rules)
   ▼
Firebase Cloud Firestore (22 logical collections incl. `conversation_turns` + 15 compound indexes, live runtime `jansetu-ai-6bbcb` with `DEMO_MODE=false`)
```

### Key Codebase Directories
- **`frontend/src/`**: Pages (`pages/`), reusable UI (`components/`), typed REST clients (`api/`), `SessionContext` (`state/`), 7 localization dictionaries (`i18n/mr-IN.json`, `hi-IN.json`, `en-IN.json`, `bn-IN.json`, `te-IN.json`, `ta-IN.json`, `gu-IN.json`), regional voice-answer parser (`utils/voiceAnswerParser.ts`), URL sanitization (`utils/safeUrl.ts`), and strict TS mirrors (`types/`).
- **`backend/app/`**: Routers (`api/v1/`), Pydantic v2 contracts (`schemas/`), domain engines (`services/`), Firestore Admin abstraction (`repositories/`), RBAC & identifier validation (`security/`), and ingestion/publishing pipeline (`ingestion/`).
- **`data/`**: `sources/manifest.json` (100 official allowlisted sources, all assigned `reviewer_id`), `drafts/` (`0` remaining post-promotion), `workflows/` (10 deep workflow bundles), `document_services/` (verified prerequisite portals), `reviewed/` (`100` promoted human-approved records: `90` `REVIEWED_DISCOVERY` + `10` `WORKFLOW_READY`), `fixtures/` (synthetic isolation tests), and verification reports.
- **`scripts/`**: `validate_catalogue.py`, `import_catalogue.py`, `generate_catalogue_report.py`, `verify_live_sources.py`, `generate_review_checklist.py`, `seed_e2e_emulator.py`, and `run_e2e_emulator.ps1`.
- **`e2e/`**: Playwright real-browser tests against Vite preview + FastAPI + Firestore Emulator.

---

## 5. Five-Domain Catalogue & Governance Model

- **Target Catalogue:** `100` unique canonical schemes (`20` each in `social_welfare`, `energy_ev`, `finance_banking`, `education`, `women_empowerment`) plus `10` deep application workflow bundles (`2` per domain).
- **Governance State Machine (`publisher.py`):** `DRAFT` → `REVIEWED_DISCOVERY` → `WORKFLOW_READY` → `STALE` / `ARCHIVED`.
  - Automated ingestion (`ingestion/fetcher.py`) enforces allowlists, `robots.txt`, rate limits, and refuses `401`/`403` and CAPTCHAs.
  - All curated items remained in `DRAFT` until explicit human reviewer sign-off (`reviewer_id`, `reviewed_at`, `approval_state=APPROVED`) via `scripts/promote_approved_catalogue.py` (`100` promoted to `data/reviewed/` and published to live `jansetu-ai-6bbcb`).
  - Citizen discovery, eligibility evaluation, planning, and grounded Q&A exclude `DRAFT`, `STALE`, `ARCHIVED`, expired, and `is_synthetic=True` records.

---

## 6. Security, Privacy & Truthful AI Safeguards

1. **Deny-by-Default Firestore Access:** `firestore.rules` sets `allow read, write: if false;` for all direct client traffic. FastAPI `AccessContext` validates session Bearer tokens (SHA-256 constant-time hash comparison), session ownership, and role gates (`citizen`, `editor`, `reviewer`, `admin`, `system`).
2. **Ephemeral Media & PII Minimization:** Voice uploads are processed strictly in memory (`persisted_recording=False`). Aadhaar, PAN, and long reference numbers are masked (`XXXX-XXXX-9012`, `MHA***8877`) before Firestore writes; no raw files or bank PINs/OTPs are collected.
3. **Full Session Purge:** `DELETE /api/v1/sessions/{id}` atomically deletes the session document plus all child `facts`, `document_checks`, `evaluations`, `plans`, `plan_tasks`, `status_events`, and `conversation_turns` documents.
4. **Prompt Injection & URL Isolation:** Conversational proposals require explicit citizen confirmation before mutating state. Official URLs must pass backend `http(s)` validation and frontend `safeExternalHttpUrl` filtering.

---

## 7. Publication, Demonstration & Release Separation

- **Implementation Status:** All `25 / 25` core prompts + Post-25..Post-32 live publication increments implemented, integrated, and tested cleanly.
- **Live Cloud Firestore Catalogue (`jansetu-ai-6bbcb`):** All `100` approved schemes (`90` `REVIEWED_DISCOVERY` + `10` `WORKFLOW_READY`, `20` per domain) published idempotently (`987` documents across `14` collections, `0` synthetic records); `80` schemes retain `[curated_payload_checksum; live_http_snapshot_pending]` provenance pending manual HTTP re-checks.
- **Isolated Automated Tests (`demo-jansetu-ai`):** Regression and Playwright E2E tests (`scripts/seed_e2e_emulator.py`) run strictly against the local Firestore Emulator (`80 passed, 5 skipped` backend `pytest`; `27 passed` Vitest; `2/2` Playwright journeys).
- **Remaining Operational Gates:** Interactive `firebase login --reauth` for CLI deploy of `firestore.rules` & `firestore.indexes.json`, Spark daily read quota reset / Blaze upgrade (or published-catalogue read caching), physical handset testing, and pilot load/backup drills detailed in [RELEASE_READINESS.md](RELEASE_READINESS.md).
