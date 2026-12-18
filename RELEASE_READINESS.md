# JANSETU AI — Release Readiness & Functional Audit

**Assessment Date:** 2026-12-18  
**Overall Readiness Verdict:**
- **Software Implementation & Live Publication:** **COMPLETE (`25 / 25` prompts + `100` schemes published into live Cloud Firestore `jansetu-ai-6bbcb`)**
- **Hackathon / Controlled Emulator Demonstration Readiness:** **READY** (isolated `e2e_*` emulator journeys + live Sarvam AI & Gemini integration verified; isolated pytest `80 passed, 5 skipped`, Playwright E2E `2/2` passed)
- **Public Production Citizen Release:** **BLOCKED ON FIREBASE CLI AUTH, SPARK QUOTA & SOURCE SNAPSHOT VERIFICATION** (`firebase deploy --only firestore:rules,firestore:indexes` returned `401`; Spark `50,000` reads/day quota hit `429 Quota exceeded` during uncached multi-workflow live probing; `80` reviewed records retain `live_http_snapshot_pending`).

---

## 1. Catalogue Coverage & Data Governance Audit

| Metric | Verified Count | Target | Status |
|---|---:|---:|---|
| Manifest Official Sources (`data/sources/manifest.json`) | `100` | `100` | `VALIDATED` |
| Unique Curated Schemes (`data/drafts/*/*.json`) | **`0`** (`0` remaining drafts) | `0` | `PROMOTED` (`100%` moved to `data/reviewed/`) |
| Detailed Application Workflow Bundles (`data/workflows/*.json`) | `10` (`2` × `5` domains) | `10` | `PUBLISHED` (integrity validated & live imported) |
| Human-Reviewed `REVIEWED_DISCOVERY` (`data/reviewed/` + live `jansetu-ai-6bbcb`) | **`90`** (`18` × `5` domains) | `90` | `PUBLISHED` (`80` retain `live_http_snapshot_pending`) |
| Human-Reviewed `WORKFLOW_READY` (`data/reviewed/` + live `jansetu-ai-6bbcb`) | **`10`** (`2` × `5` domains) | `10` | `PUBLISHED` (`987` live docs across `14` collections) |
| Synthetic Fixtures Leaked to Citizen Retrieval | `0` | `0` | `PASS (isolated)` |

See consolidated checklists in [data/CATALOGUE_REPORT.md](data/CATALOGUE_REPORT.md), [data/SOURCE_VERIFICATION_REPORT.md](data/SOURCE_VERIFICATION_REPORT.md), and [data/HUMAN_REVIEW_CHECKLIST.md](data/HUMAN_REVIEW_CHECKLIST.md).

---

## 2. Requirements Coverage Matrix (`context.md` Section 11 & 12)

### Functional Requirements (`F01`–`F22`)
| ID | Priority | Status | Implementation Evidence |
|---|---|---|---|
| `F01` | P0 | **Verified** | Native `mr-IN`, `hi-IN`, `en-IN` i18n dictionaries, `LanguageSelectPage`, persistent mid-journey switching. |
| `F02` | P0 | **Verified** | `VoiceRecorder` + `AudioPlayer` + Sarvam `saaras:v4` / `bulbul:v4-flash` with verified mic-denied text fallback. |
| `F03` | P0 | **Verified** | `LLMReasoningService` + `RetrievalService` (`<= 10` matches, `DRAFT` exclusion, empty/no-match safe states). |
| `F04` | P0 | **Verified** | `QuestionnaireService` + `EligibilityPage` adaptive deduplication, fact reuse, `"I don't know"`, and skip support. |
| `F05` | P0 | **Verified** | Voice transcript & extracted numeric answers require explicit citizen confirmation before rule evaluation. |
| `F06` | P0 | **Verified** | Deterministic Kleene K3 engine (`eligibility.py`) supporting all 12 operators, boundaries, conflicts & evidence refs. |
| `F07` | P0 | **Verified** | `SchemeDetailsService` + `SchemeDetailsPanel` showing verified facts vs. explicit unavailable states. |
| `F08` | P0 | **Verified** | Distinct `WORKFLOW_READY` vs. `REVIEWED_DISCOVERY` gating across `/need`, `/eligibility`, `/schemes`, and `/apply`. |
| `F09` | P0 | **Verified** | `ApplicationPlannerService` + `ApplicationGuidePage` with `noopener noreferrer` external new-tab links. |
| `F10` | P0 | **Verified** | `DocumentReadinessService` + `DocumentChecklist` with conditional applicability & alternative groups. |
| `F11` | P0 | **Verified** | `DependencyResolutionService` topological graph traversal, cycle breaking & `DependencyResolutionView`. |
| `F12` | P0 | **Verified** | Firestore session/plan persistence + same-browser resumption across reloads and new-tab portal visits. |
| `F13` | P0 | **Verified** | `GroundingService` + `ConversationalOrchestratorService` + `StageAssistantPanel` with abstention & injection guard. |
| `F14` | P0 | **Verified** | `ApplicationReadinessService` + `/review` + `/follow-up` separating `CITIZEN-REPORTED` from `official_verified`. |
| `F15` | P0 | **Verified** | `publisher.py` human review state machine, immutable versions, checksum/expiry anomaly flagging (`STALE`). |
| `F16` | P0 | **Verified** | Consent gate, `401`/`403` Bearer isolation, masked PII, zero raw audio persistence, full cascading `DELETE /sessions/{id}`. |
| `F17` | P1 | **Implemented (Configurable Off by Default)** | In-memory PDF/`Tesseract` local OCR endpoint with `OCR_ENABLED=false` default, masking, and explicit confirmation gate. |
| `F18` | P1 | **Implemented (Textual Visual Guides)** | Structured `visual_guide` & `illustration_ref` fields rendered safely on `TaskChecklist`; external portal screenshots omitted cleanly. |
| `F19`–`F22` | P1–P2 | **Deferred Scope (Post-MVP)** | Aggregated analytics cohorts, consented helper tokens, authorized official status webhooks, and IVR/WhatsApp channels intentionally deferred. |

### Non-Functional Requirements (`N01`–`N15`)
- **N01–N02 Latency Targets:** Observed local emulator rule/plan API latency (`10.57–149.43 ms`) and Sarvam TTS/STT/LLM (`741.9–820.0 ms`); Gemini `gemini-2.5-flash` averaged ~`4.22 s` on tested turn.
- **N04–N05 Deterministic Rule & Doc Recall:** `100%` pass across all unit/boundary/conflict/cycle test fixtures.
- **N07–N13 Accessibility, Resilience, Auth & E2E:** Mobile (`375×812`) & desktop responsive layout, keyboard/focus states, AA contrast Brutalist palette, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`), `validate_identifier`, URL sanitization, and both Playwright E2E dependency journeys (`2/2`) passed.
- **N14–N15 Load & Backup Drills:** Staged 100-session concurrent pilot load test and production backup/recovery drill remain **pre-pilot production operational tasks** once production hosting and reviewed data are provisioned.

---

## 3. Release Blockers & Known Limitations

1. **Firebase CLI Deploy Authentication (`401`):** `firebase deploy --only firestore:rules,firestore:indexes --project jansetu-ai-6bbcb --non-interactive` failed with `HTTP Error: 401` on `serviceusage.googleapis.com`; interactive `firebase login --reauth` is required to deploy `firestore.rules` and the `15` compound indexes in `firestore.indexes.json`.
2. **Cloud Firestore Spark Read Quota (`429 Quota exceeded`):** Live Cloud Firestore (`jansetu-ai-6bbcb`) exhausted the Spark free-tier `50,000` reads/day cap during uncached collection-scan live API verification (because discovery/eligibility/readiness services currently read full published collections per request). Live verification succeeded for `987`-doc publication, idempotency (`100` skipped), 5-domain/7-locale discovery, `conversation_turns`, Shravan Bal eligibility (`PASS`), and `2` of `10` workflow journeys before `429` blocked the remaining `8` live workflow checks and live HTTPS preview startup until quota resets or Blaze + short-TTL read caching are enabled.
3. **Inaccessible / Gated Live Sources (`80` `live_http_snapshot_pending`):** While all `100` schemes received human reviewer approval (`reviewer_id=reviewer_human_owner`) and were published into `jansetu-ai-6bbcb`, `80` schemes preserve `[curated_payload_checksum; live_http_snapshot_pending]` (`4` gated by `robots.txt`/CAPTCHA, `29` SSL/timeout unreachable) and should be refreshed manually before broad public traffic.
4. **Gemini Free-Tier Burst Sensitivity & Pilot Load Drills:** Under rapid back-to-back calls, `gemini-2.5-flash` occasionally triggered upstream fallback (keep `LLM_PROVIDER=sarvam` as primary), and `100`-user pilot load/backup drills + physical handset testing remain pre-launch operational tasks.
