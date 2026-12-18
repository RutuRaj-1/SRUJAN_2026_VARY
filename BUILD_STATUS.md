# JANSETU AI — Build Status

Tracks the locked 25-prompt implementation sequence defined in `context.md` (Section 22).

## Summary

- **Current Phase:** Prompt 07 Complete (Ready for Prompt 08)
- **Completed Prompts:** 7 / 25
- **Active Blockers:** Human reviewer sign-off required before promoting the 40 `DRAFT` schemes (`20 social_welfare` + `20 energy_ev`) and 4 workflow bundles to `data/reviewed/` and importing into Firestore; production Firestore credentials remain unconfigured by design

## Prompt Tracker

| Prompt | Increment | Status | Verification / Notes |
|---|---|---|---|
| 01 | Monorepo structure, React/Vite/TS/Tailwind/i18next shell, FastAPI `/api/v1/health`, smoke integration, env examples, Firestore deny-by-default rules, README & BUILD_STATUS | `COMPLETED` | Backend `pytest` (2/2 passed), frontend `tsc -b --noEmit`, `vitest run` (2/2 passed), `vite build` passed, live `/api/v1/health` CORS + Vite proxy connectivity verified (HTTP 200) |
| 02 | Firebase Admin SDK lazy connection, emulator config, repository interface, access boundary & connection test | `COMPLETED` | `firebase-admin` installed; lazy client + `FirestoreRepository` + `AccessContext` boundary; `pytest` inside Firestore Emulator (`15 passed`: 14 unit/mocked + 1 real emulator CRUD/health probe smoke); frontend `tsc`, `vitest` (2/2), `vite build` passed; live production Firestore not tested by design |
| 03 | Pydantic & TypeScript models, Firestore collection/document design, typed rule/doc/task schemas, indexes & validation fixtures | `COMPLETED` | Strict Pydantic + TypeScript schemas (`catalogue`, `documents`, `rules`, `session`, `integrity`), 14 compound indexes in `firestore.indexes.json`, `ValidatedFirestoreStore` owner/session/immutability/synthetic guards, synthetic fixtures; backend `pytest` inside Firestore Emulator (`23 passed`), frontend `tsc`, `vitest` (`3 passed`), `vite build` passed |
| 04 | Controlled data ingestion pipeline, source manifest, JSON extraction/validation, dedup, coverage levels & CLI import dry run | `COMPLETED` | Implemented `app/ingestion/` (HTTPX `SafeHttpFetcher` with allowlist/`robots.txt`/rate-limit/CAPTCHA checks, BeautifulSoup HTML + `pypdf` PDF extractors with field-level `FieldEvidence`, `DRAFT`-only normalizer, deduplication, SHA-256 hashing, validator), extended `data/sources/manifest.json`, implemented `scripts/validate_catalogue.py` & `scripts/import_catalogue.py --dry-run`; backend `pytest` inside Firestore Emulator (`30 passed`), CLI dry-run & validation passed, frontend `tsc`/`vitest` (`3 passed`)/`vite build` passed |
| 05 | Reviewer publishing workflow, transactional Firestore import, immutable versions, stale/conflict checks & coverage counters | `COMPLETED` | Implemented `TransactionSession`/`run_transaction` in `FirestoreRepository`, `app/ingestion/publisher.py` (state transitions, explicit reviewer/evidence gates, `ReviewedCatalogueRecord`, transactional idempotent import + atomic `audit` records, checksum/expiry/rule/conflict detection & `STALE` flagging, `CatalogueStats`), and `scripts/import_catalogue.py --execute --stats --check-freshness`; backend `pytest` inside Firestore Emulator (`36 passed`), CLI emulator verification passed, frontend `tsc`/`vitest` (`3 passed`)/`vite build` passed |
| 06 | Curate up to 20 verified social-welfare schemes (senior-citizen focus) & priority workflow | `COMPLETED` | Curated 20 distinct `social_welfare` `DRAFT` schemes under `data/drafts/social_welfare/` (MH + Central, prioritizing senior citizens & vulnerable households, Oct 2026 NSAP update included), populated 20 manifest sources in `data/sources/manifest.json`, authored 2 detailed `DRAFT` workflows (`Shravan Bal` senior-citizen pension + `Sanjay Gandhi Niradhar` with Aaple Sarkar/UDID dependency graphs) and `data/document_services/maharashtra_social_welfare_services.json`; `validate_catalogue.py` & `import_catalogue.py --dry-run` passed (`20` valid `DRAFT`, `0` errors/duplicates, `0` reviewer-approved imported into Emulator because reviewer approval was not simulated); backend `pytest` inside Firestore Emulator (`38 passed`), frontend `tsc`/`vitest` (`3 passed`)/`vite build` passed |
| 07 | Curate up to 20 verified energy/EV schemes (citizen vs business distinction) | `COMPLETED` | Curated 20 distinct `energy_ev` `DRAFT` schemes under `data/drafts/energy_ev/` (MH + Central, differentiating `household`/`individual`/`farmer`/`business`, PM E-DRIVE 2028 validity & closed L5 e-auto/private-4W exclusions, curated payload checksums explicitly distinguished from live HTTP snapshots), updated `data/sources/manifest.json` (40 total sources + `mahadiscom.in`/`mahaurja.com`/`eeslindia.org` allowlisted), authored 2 detailed `DRAFT` workflows (`PM Surya Ghar` rooftop solar + `PM E-DRIVE` EV with MSEDCL/UIDAI/RTO dependency graphs) and `data/document_services/energy_ev_prerequisite_services.json`; `validate_catalogue.py` & `import_catalogue.py --dry-run` passed (`40` valid `DRAFT`, `0` errors/duplicates, `0` reviewer-approved imported into Emulator); backend `pytest` inside Firestore Emulator (`40 passed`), frontend `tsc`/`vitest` (`3 passed`)/`vite build` passed |
| 08 | Curate up to 20 verified finance/banking government programmes (informational only) | `PENDING` | — |
| 09 | Curate up to 20 verified education schemes & Maharashtra scholarship + prerequisite journey | `PENDING` | — |
| 10 | Curate up to 20 verified women-empowerment schemes & verify unique catalogue totals | `PENDING` | — |
| 11 | App locale selection, i18n, guest/saved session contracts, 8-screen route layout & state persistence | `PENDING` | — |
| 12 | Configurable Sarvam STT/TTS backend adapters, mic/audio playback, text fallback & error states | `PENDING` | — |
| 13 | Source-grounded intent extraction (Sarvam/Gemini) & Firestore-backed multilingual retrieval | `PENDING` | — |
| 14 | Need intake & candidate discovery experience with shared conversation panel & real catalogue results | `PENDING` | — |
| 15 | Deterministic typed tri-state eligibility evaluator, evidence refs, boundary & conflict tests | `PENDING` | — |
| 16 | Adaptive question selector & eligibility MCQ/voice interface with confirmed fact reuse | `PENDING` | — |
| 17 | Eligible/uncertain/unmet shortlist, reason explanations & selected scheme persistence | `PENDING` | — |
| 18 | Detailed scheme information & official source/version view | `PENDING` | — |
| 19 | Conditional document checklist, official alternatives, optional synthetic OCR & gap detection | `PENDING` | — |
| 20 | Prerequisite service graph traversal, cycle detection & document obstacle resolution screen | `PENDING` | — |
| 21 | Personalized application task planner, new-tab official links, persisted progress & resume | `PENDING` | — |
| 22 | Shared conversational orchestration, grounded step-specific Q&A & consistent voice/text outputs | `PENDING` | — |
| 23 | Pre-submission readiness review & submission/follow-up guidance with self-reported provenance | `PENDING` | — |
| 24 | Security/privacy/auth checks, accessibility, multilingual & two-journey E2E tests | `PENDING` | — |
| 25 | Final integration, deployment readiness, catalogue/test coverage audit & release gate | `PENDING` | — |
