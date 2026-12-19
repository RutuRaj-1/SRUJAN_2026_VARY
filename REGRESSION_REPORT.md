# REGRESSION_REPORT.md — Iterative Test & Defect Resolution Summary

**Date:** 2026-12-19

## 1. Iteration Progression

| Iteration | Scope | Result | Key Findings & Actions |
|---|---|---|---|
| **Baseline (Iter 0)** | Existing Backend (`85`), Frontend Vitest (`27`), Catalogue (`100`), Playwright E2E (`2`) | Backend `80 passed, 5 skipped`; Frontend `27/27`; Catalogue `100/100`; Playwright `1 passed, 1 failed` (`Journey 2`) | Discovered `DEF-003` (`Journey 2` question-load race), `DEF-002` (`168` `document_checks` N+1 queries), `DEF-004`/`005` mobile & drawer layout issues |
| **Exhaustive 10-Workflow Addition (Iter 1)** | Added `test_exhaustive_10_workflows_and_resilience.py` (`12` tests covering all 10 `WORKFLOW_READY` schemes, 7-language switch, security/resilience) | Initially failed on shared `30 req/min` wizard rate limit (`DEF-001`) | Fixed `RateLimitExceededError` message & raised shared wizard rate limit to `90 req/60s` (`speech.py` kept at `20 req/60s`); aligned test assertions with exact Pydantic contracts |
| **Final Regression (Iter 2)** | Full Backend (`97`), Frontend Vitest (`27`) + `tsc` + PWA build, Playwright E2E (`2`), Chromium 11-viewport & 49-route matrix, Staged Load (`1..100` users) | **Backend `92 passed, 5 skipped`** (`RUN_LIVE_*=0`); **Frontend `27/27` (`16` files)**; **Playwright E2E `2/2` (`20.0s`)**; **Chromium UI `11/11` viewports & `49/49` locale×route `0px` overflow**; **Load `1,302` reqs `0.0%` errors** | Bounded live AI check (`RUN_LIVE_AI_TESTS=1`) observed `fallback_used=True` on 1 of 7 live LLM calls while still returning accurate domain via `rule_fallback`; Firefox/WebKit & physical handsets remain `BLOCKED` |

## 2. Module-Wise Final Results
- **Catalogue Validation (`scripts/validate_catalogue.py`):** `100/100` valid (`90` `REVIEWED_DISCOVERY`, `10` `WORKFLOW_READY`, `0` errors, `0` duplicates).
- **Backend Unit & Integration (`pytest`, isolated emulator):** `92 passed, 5 skipped` (`4` live AI/Sarvam skipped in deterministic mode, `1` live Firestore smoke test intentionally skipped to protect live quota).
- **Frontend TypeScript (`tsc -b --noEmit`):** `0` errors.
- **Frontend UI (`npx vitest run`):** `16` files passed, `27/27` tests passed.
- **Frontend PWA Build (`vite build`):** `1.30s`, `0` warnings, `41` precached entries (`1181.18 KiB`).
- **Playwright E2E (`scripts/run_e2e_emulator.ps1`):** `2/2` passed (`Journey 1: 8.5s`, `Journey 2: 10.2s`).
- **Responsive & 7-Language Visual Audit (`run_ui_audit_after.mjs`):** `11/11` viewports (`320×640`..`1920×1080`) + `20px` enlarged font + `49/49` locale×route matrix at `0px` overflow; `firefox`/`webkit` `BLOCKED` by local binary mismatch (`firefox-1509` vs `1589`, `webkit-2248` vs `2413`).
