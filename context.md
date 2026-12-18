# JANSETU AI — Master Implementation Context

**Version:** 2.1 (Firebase NoSQL architecture and 25-prompt build sequence)  
**Date:** 18 December 2026  
**Problem statement:** PS28 — AI-Based Multilingual Voice Assistant for Government Services  
**Product:** JANSETU AI — Citizen-to-Entitlement Intelligence Platform  
**Tagline:** From Voice to Entitlements  
**Purpose:** This file is the canonical context for developers, AI coding assistants, product designers, testers and the hackathon team. It incorporates the revised seven-stage journey described by the team and both handwritten flow diagrams. It supersedes the earlier PRD/SRS only where the scope and implementation decisions explicitly change below; the earlier safety, privacy and explainability requirements remain applicable.

## 1. Executive decision

Build a mobile-first, multilingual conversational application copilot for Indian government schemes. A citizen describes their need in their chosen language using speech or text. The system identifies relevant services, asks adaptive eligibility questions, optionally helps assess document readiness, explains the best-matching schemes, guides the citizen through official application portals, resolves missing-document dependencies, performs a pre-submission readiness review, and provides post-submission guidance and status information.

The product is not another scheme catalogue or a generic chat interface. It is a deterministic, auditable application workflow with AI for language understanding, information retrieval and plain-language explanations. The core deliverable is the correct next action for a citizen, from need to official application preparation.

**Scope approved by the team's revised concept:**

- Target catalogue: 100 distinct schemes, 20 per primary domain across five domains. Each record must have verifiable official source metadata; do not claim 100 fully supported schemes until they actually pass review. Do not invent missing schemes to reach the quota.
- Five domains: (1) social welfare with senior-citizen focus, (2) energy and electric mobility, (3) finance and banking government programmes, (4) student education and scholarships, (5) women empowerment.
- Initial geography: Maharashtra and selected centrally applicable programmes; a state filter and explicit jurisdiction must be present. Other state-specific schemes may be listed only if validated. Birthplace, residence, domicile and nationality are different facts and must not be conflated.
- Supported end-to-end voice/text locales (expanded post-Prompt 25): Marathi (`mr-IN`), Hindi (`hi-IN`), Indian English (`en-IN`), Bengali (`bn-IN`), Telugu (`te-IN`), Tamil (`ta-IN`), and Gujarati (`gu-IN`). Marathi, Hindi, and English dictionaries are verified; regional-script dictionaries (`bn-IN`, `te-IN`, `ta-IN`, `gu-IN`) and machine-translated fallback scheme copy are clearly labelled in-app as machine-translated and awaiting native-speaker review.
- Eight citizen modules unified cleanly into an accessible first-visit seven-language welcome modal (`LanguageSelectionModal`) plus seven workflow stages anchored by a voice-first root conversational workspace (`/` and `/need`) and horizontal seven-step navigation bar. A persistent grounded conversational assistant and privacy-filtered session chat history remain available across the journey.
- Optional document upload in eligibility and document-resolution stages; the citizen can instead answer questions/check document possession. Real sensitive documents are excluded from the hackathon demo; use synthetic examples.
- Government portals open in a new tab. JANSETU maintains its own saved state, does not inspect external tabs, and never claims to submit or verify government applications without authorised integrations.

**Recommended delivery split:** 100 is the catalogue target, not a guarantee of 100 equally deep application workflows. Aim for 2 genuinely end-to-end demo journeys, 10–15 fully reviewed workflow-ready records (at least one in each domain where possible), and expand the remaining reviewed catalogue to full depth iteratively. A discovery-only record must clearly display that complete application assistance is unavailable. The team may increase full workflow coverage if verified data and time permit.

## 2. Problem and research rationale

Citizens face six connected barriers: awareness, language/comprehension, eligibility, documentation, execution, follow-up. Online availability does not guarantee the ability to complete administrative tasks independently.

| Evidence | Interpretation |
|---|---|
| MoSPI CMS-T 2025: 86.3% of households had internet access on household premises; 85.5% had at least one smartphone. [R1] | Mobile-first digital assistance is realistic for many households, but not all. |
| NCAER June 2026 analysis of IHDS-III (2022–24): 11.4% of households reported internet use for government services; about one in five households using digital services depended on external assistance. [R2] | Access and independent use are separate problems. These survey figures cannot be subtracted from the MoSPI access figure to calculate exclusion. |
| Gupta (2026), randomized experiment for a specific Delhi cash transfer programme for poor women: basic assistance and intensive assistance increased average application rates by 41% and 70%, respectively, in the study setting. [R3] | Application assistance is a promising mechanism. Do not generalize these effect sizes or claim they are JANSETU results. |
| myScheme already provides discovery, scheme-specific eligibility questions, a Hindi/English voice-enabled conversational chatbot and redirects to official applications. [R4] | Search, voice and eligibility alone are not novel. |
| Haqdarshak already provides multilingual discovery, eligibility, assisted applications and post-application support. [R5] | Do not claim that nobody else assists citizens through the complete journey. |
| Sarvam publishes a government scheme voice agent example. [R6] | Build a differentiated workflow and policy data layer, rather than presenting a voice API wrapper as innovation. |

### Product differentiation

1. **Need-to-entitlement matching:** map everyday requests to government schemes, not required knowledge of scheme names.
2. **Adaptive Eligibility Intelligence:** reuse confirmed facts and ask only those needed to distinguish candidate rules; display exact unmet, unknown and satisfied criteria.
3. **Document Readiness Intelligence:** optional OCR extraction and rule-based completeness, date and mismatch checks, with citizen confirmation. Not government authenticity verification.
4. **Cross-service Dependency Resolver:** link a missing prerequisite to a real issuance/renewal/correction service, recursively resolve prerequisites, return ordered actions and explain blockers.
5. **Contextual Application Copilot:** curated portal-specific step cards, text, audio, appropriately licensed/synthetic visual instructions, progress persistence and Q&A linked to the active step.
6. **Source-grounded outcome guidance:** rule/version references, source freshness, official links, clearly labelled self-reported progress and official verification boundaries.

The strongest demo is not 100 scheme cards. It is a citizen's voice request progressing through a real obstacle to a correct next action, with the agent remembering the context upon return.

## 3. User roles and design principles

- **Guest citizen:** search and ask without account; a short-lived, scoped session supports temporary progress.
- **Saved-plan citizen:** optional authenticated account to resume cross-device journeys; delete or export own plan.
- **Content editor:** creates sourced scheme, rule, question and workflow drafts.
- **Content reviewer:** verifies evidence and publishes versions; independent review where feasible. Content editors do not publish unreviewed AI extraction.
- **Administrator:** manages catalogue health and aggregated feedback; no unrestricted personal data browsing.
- **Authorised helper (future):** citizen-consented, expiring and minimum-scope access to a plan summary.

Do not equate literacy and input mode: any user may choose text, voice, MCQ or a combination. Use clear language, large tap targets, text alternatives, accessible keyboard focus, audio play/pause/replay, screen-reader labels and colour-independent status labels. Do not require a long profile questionnaire before the user receives value. Provide a persistent "I don't know" option and local-language explanations for difficult questions.

## 4. Eight-screen experience and complete seven-stage workflow

### Welcome Modal & Root Entry — Seven-language modal and accessibility preferences

- `LanguageSelectionModal` opens automatically on first visit with rotating native-script headings every 3 seconds (`mr-IN`, `hi-IN`, `en-IN`, `bn-IN`, `te-IN`, `ta-IN`, `gu-IN`), manual pause/resume, `prefers-reduced-motion` support, focus trapping, and explicit local persistence (`jansetu.locale.v1`), while remaining re-openable anytime from the minimal top header without losing journey state.
- Set React i18n locale and document `lang`; persist explicit locale and optional audio preference.
- Use static, reviewed locale dictionaries for every UI label, button, empty state, privacy notice and error. Do not call translation API each time a button renders.
- Store canonical policy facts, IDs, amounts, dates, operators and codes independently of UI locale. Backend response adapts language, not database schema.
- Permit language switching at any stage without losing context; translate explanation or use reviewed cached content, not rules. Keep source title/link in original language where appropriate.

### Unified Step 1 (`/`, `/need`) — Voice-First Conversational Workspace & Candidate Discovery

Prompt: "What is your problem today?" (localized), placed prominently below the horizontal seven-step navigation bar with no permanent sidebar.

- Inline consent gate (`consent_accepted=true`) must be acknowledged before guest session creation or message persistence.
- Supports two voice interaction modes alongside text fallback:
  - **Voice Dictation:** Sarvam STT returns editable transcript in the composer before submission.
  - **Voice Conversation:** Sarvam STT → grounded discovery & conversational orchestrator (`POST /api/v1/conversation/message` with idempotency, privacy masking, and Firestore `conversation_turns` persistence) → automatic Sarvam TTS playback without overlapping microphone capture and speaker playback.
- Displays retrieved reviewed scheme cards (`WORKFLOW_READY` / `REVIEWED_DISCOVERY` only), clarifying questions, and recommended next actions directly inside the conversation stream, plus concise localized overview sections below (About JANSETU AI, Five Scheme Domains, Seven-Step Process, Voice Accessibility, and Privacy Practices).

- Citizen types or records a short voice turn. Display original speech transcript; allow editing.
- Extract structured intent: domain(s), goal, state of residence if volunteered, explicit constraints, known facts and missing context. Do not guess income, category, disability, gender, age or financial details.
- Search the 100-record catalogue using reviewed tags, title/alias, locality, keyword/full-text and optional semantic matching. Retrieve top 5–10 candidates (or fewer if only a few match), never force a fixed number.
- Use discovery status, date and audience type filters. Do not silently exclude uncertain candidates when facts are missing.
- Return relevant cards with benefit summary, reason for match, scope, official source, availability and button to proceed. Initial match is not eligibility.

**Outputs:** confirmed intent, candidate service/version IDs, preliminary relevance reasons, source refs, next stage.

### Stage 2 / Screen 2 — Adaptive eligibility assessment and optional document inputs

- Collect only fields used in candidate schemes, e.g. state/domicile if applicable, age, income band or exact income only if needed, education level, occupation, course/admission type and other verified criteria.
- Render short grouped MCQ cards or one-at-a-time voice prompts. Ask relevant, reusable questions; prioritize questions that distinguish candidates. Include "I don't know", skip, edit, and clarify.
- When speech predicts a high-impact value (income, dates, state, identity category), require explicit text/voice confirmation before evaluation. Normalize ₹ values, lakh/crore units, dates and state codes.
- Document upload optional: ask permission and explain purpose; use synthetic test documents in demo. OCR produces typed candidate facts and quality indicators, not trusted values. Confirm extracted details with user. Avoid full-document storage or full Aadhaar, bank numbers, passwords, OTPs.
- Rule engine evaluates PASS, FAIL, UNKNOWN on reviewed source version. If rule coverage incomplete or disputed, mark uncertain. Show schemes grouped by potential eligibility, more information needed and unmet criteria; do not hide possible alternatives.
- "Potentially eligible" means preliminary screening, never approval. Show basis and remaining conditions.

**Outputs:** confirmed typed fact set with provenance; per-scheme rule evaluation and explanation; eligible/uncertain/unmet shortlist.

### Stage 3 / Screen 3 — Shortlisted schemes and detailed knowledge retrieval

Show relevant shortlisted schemes; citizen chooses one. Display:
- official name and verified scheme description;
- benefit type/value only where source confirms it;
- application period/deadline and current status only where known;
- eligibility reasons and outstanding requirements;
- required, conditional and alternative document groups;
- application channel (portal, institutional, bank, dealer, service centre or offline);
- issuing authority and official information/application links;
- last reviewed and effective date; source citations.

Use RAG to explain approved facts in selected language. Do not search the open web at every turn for unsupported policy. If data is stale or missing, offer official source and describe the gap. A scheme may require institutional or assisted application; online self-service is not assumed.

### Stage 4 / Screen 4 — Portal-specific application assistance

- Generate an action plan from curated application instructions linked to scheme version. Each task has title, step number, description, prerequisite IDs, official source, completion criteria, optional visual help, expected input type and blocker.
- Render the next actionable step, completed/remaining checklist, explanation of fields, and an always-available conversational Q&A panel.
- Use only official reviewed portal URLs, including proper deep links where available. Open external portal from an explicit user click using a new tab and safe `noopener noreferrer` link; preserve local/backend plan.
- User can return and select which step was completed or describe the current issue. Browser visibility/return events may prompt "Resume your plan?" only; they cannot infer what fields were completed or whether submission occurred.
- Illustrations must be our own schematic visuals or authorised, public screenshots/guides with source, date, redaction and alt text. Do not copy proprietary UI identically or imply live screenshot access. Show generic field annotations if official interface changes.
- No reading, injecting, autofilling or monitoring external government tabs, no browser bypass, no credential or OTP capture. An official integration requires explicit authorization and a documented contract.

### Stage 5 / Screen 5 — Obstacle and document resolution (conditional loop)

If a document is missing/expired/uncertain/mismatched, branch to document assistance:
- Identify applicable required group, what is missing and the official reason it matters.
- Determine acceptable alternative documents where official rules permit (ANY/ALL group logic).
- Find real document issuance, correction or renewal service using separate prerequisite service records.
- Generate ordered action plan, including issuer, verified alternative, requirements, official link, known fee/timeline (or unknown), non-online option, and relevant source.
- Save original scheme workflow as BLOCKED, not rejected by government. Mark tasks completed only after citizen confirmation or verified evidence, with provenance.
- On return, re-check missing items and resume Stage 4 / 6. If no reviewed resolution path exists, remain blocked and point to official assistance. Do not invent an acceptable document or issuance service.

### Stage 6 / Screen 6 — Pre-submission readiness, doubts and review

- Summarize confirmed facts, sources, required groups, completion indicators, pending checks and gaps.
- Ask citizen to confirm information manually; allow edits and re-run affected rules/tasks.
- Explain doubtful fields or official form requirements in both text and audio; avoid asking for sensitive form values. OCR confidence is separate from policy evaluation.
- Report readiness as completion of applicable document/checklist groups, not approval probability.
- Do not label a file authentic, government-verified, accepted, or a citizen officially approved based on OCR, format, or internal review.
- Only after blockers are resolved, show next official submission instructions. A user can still visit the source when uncertain; do not misrepresent whether they should apply.

### Stage 7 / Screen 7 — Submission guidance, follow-up and tracking

- Provide checklist for official submission, official portal / assisted channel, receipt guidance, known official processing timeline or explicitly "not published/varies", expected next event and contact/correction route.
- Allow citizen to mark submission as reported and voluntarily record a minimal application reference if needed. Never require bank credentials or OTPs. Mask sensitive references.
- Always distinguish JANSETU plan progress from official status: DRAFT, SCREENING, BLOCKED, READY_FOR_REVIEW, HANDED_OFF, SUBMISSION_REPORTED, CORRECTION_REPORTED, OUTCOME_REPORTED, CLOSED.
- Officially verified submission/payment/approval only after an authorized provider sends trusted evidence (future feature).
- User can return, resume an action plan, update self-reported status, ask doubts or delete their session. No guarantee about benefit receipt or settlement time.

### State machine

```mermaid
flowchart TD
  L[Locale selection] --> N[Need intake]
  N --> D[Candidate discovery]
  D --> E[Adaptive eligibility]
  E --> S[Scheme shortlist and details]
  S --> A[Application guide]
  A --> B{Document obstacle?}
  B -->|Yes| R[Prerequisite resolution]
  R -->|User confirms completion| A
  R -->|Unresolved| X[Blocked with official help]
  B -->|No| V[Pre-submission review]
  V -->|Missing or changed facts| E
  V -->|Review complete| H[Official submission guidance]
  H --> T[Reported progress and tracking information]
  T -->|Correction needed| A
```

Navigation is not artificially linear: Stage 5 is conditional, eligibility may be revisited, and every active stage supports contextual Q&A. Persist selected scheme ID, source/rule version, current task ID, confirmed facts, blocked-task graph and history (minimal and scoped).

## 5. Technical architecture (initial release)

```text
React + TypeScript + Tailwind + i18next (PWA)
         | HTTPS / local-language JSON / transient audio
FastAPI gateway + Pydantic + auth/session scopes
         |
         +-- SpeechAdapter: Sarvam STT/TTS (+ optional translation)
         +-- LLMAdapter: Sarvam chat / Gemini fallback selected by configuration
         +-- Orchestrator: explicit bounded state machine
               +-- intent extraction / adaptive question selection
               +-- catalogue retrieval (keywords + filters; vectors optional)
               +-- deterministic eligibility evaluator
               +-- document OCR and validation adapter (optional)
               +-- service dependency graph / plan generator
               +-- source-grounded answer renderer and response validation
         |
Firebase Cloud Firestore : reviewed catalogue, facts, rules, plans, sources, audit
         |
Versioned JSON seed files / controlled ingestion / reviewer workflow
```

Do not build microservices, an autonomous multi-agent swarm, LangGraph, a graph database, or a separate vector database unless proven necessary. A modular FastAPI monolith is adequate for 100 schemes. Graph edges are Firestore documents and are traversed in Python. Implement the same source-grounded logic for both voice and text. AI is not the policy engine and does not execute arbitrary browser or database actions.

| Layer | Recommended technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind, i18next, React Router, TanStack Query or controlled fetch |
| Audio | Browser MediaRecorder / getUserMedia with permission, short recording, Blob/FormData; HTML audio player |
| Backend | Python, FastAPI, Pydantic, HTTPX (async), Uvicorn |
| Persistent DB | Firebase Cloud Firestore (NoSQL), Firebase Admin SDK in FastAPI, Firestore indexes and deny-by-default client rules, Firebase Auth optional for saved plans |
| Retrieval | Firestore indexed filters + normalized aliases and keywords ranked in Python; optional semantic retrieval only after evaluation |
| Conversation | Sarvam 105B chat through v2 API, validated structured output; Gemini structured-output adapter alternative |
| STT | Sarvam Saaras v4; set locale and transcription mode, confirm critical values |
| TTS | Sarvam Bulbul v4 Flash; pin model and tested locale-compatible speaker |
| Translation | Static reviewed UI locale files; Sarvam Translate or Mayura optional for dynamic explanation, cached by source version |
| OCR | Local Tesseract/PaddleOCR for synthetic images and PDFs; confirmation and typed validation; do not assume robust accent/handwriting support |
| Ingestion | Python requests/httpx, BeautifulSoup, PDF text extraction, manual review; Playwright only where permitted and necessary |
| Testing | Pytest, Vitest, Playwright E2E, accessibility checks |
| Deployment | Vercel for frontend, approved Python hosting (e.g. container-compatible host), Firebase Cloud Firestore; separate demo credentials |
| Observability | Request IDs, redacted error logs, provider health, latency, aggregate funnel events |

## 6. APIs and multilingual audio: exact implementation baseline

### Sarvam AI integration

Official docs retrieved 18 Dec 2026 report the following; validate model availability, quotas, usage rights, data retention and exact SDK schema against your actual account before deployment.

| Capability | API / model | Use |
|---|---|---|
| Short speech-to-text | POST https://api.sarvam.ai/speech-to-text, multipart file, `model=saaras:v4`, `mode=transcribe`, `language_code=mr-IN/hi-IN/en-IN` | Text transcript. REST limit 30 sec; recommend 10–20 sec push-to-talk clips. WebM supported; prefer mono 16 kHz when controlled. |
| Conversational reasoning | POST https://api.sarvam.ai/v2/chat/completions, model `sarvam-105b` or `sarvam-105b-conversations` | Structured intent/draft explanations from allowed evidence. Check structured-output support for selected model; validate with Pydantic regardless. |
| Text-to-speech | POST https://api.sarvam.ai/text-to-speech, JSON `text`, `language_code`, `model=bulbul:v4-flash`, compatible speaker | Returns audio as base64 in `audios`; server decodes/sends audio or a scoped reference. Max 2,500 chars per request. |
| Translation optional | POST https://api.sarvam.ai/translate | Translate dynamic explanatory content if needed; use reviewed labels, confirmation and locale caching. |
| Streaming later | Official WebSocket / HTTP streaming APIs | Lower perceived latency, partial STT and playback; not necessary for first working push-to-talk demo. |

All API keys remain on the FastAPI server. Authenticate upstream using `api-subscription-key` header. No direct client access to the vendor secret. Pin models via configuration; never hardcode secrets. Saaras documentation lists 22 Indic-language support plus English recognition; TTS docs list 11 language codes including Marathi/Hindi/English. The supported end-to-end language set is the intersection of reliable input, output and localization, not STT's maximum language count.

**Voice flow**

1. User selects language and records a turn or types.
2. Browser sends recorded audio with a session ID and locale over HTTPS to FastAPI or sends text directly.
3. STT returns original-language text; user can edit transcript before sending high-impact answers.
4. Orchestrator calls only typed internal functions: detect intent, retrieve records, evaluate rules, resolve graph, return next action.
5. Return a structured response with localized `display_text`, `spoken_text`, scheme cards, question options, evidence refs and action plan diff. Display the text immediately; TTS synthesizes a concise equivalent spoken response.
6. Play the audio automatically only when user enabled voice output and browser interaction permits; show explicit play/replay/pause, speed preference and stop controls. Never block response text on TTS failure.
7. Persist workflow updates and accept next voice or text turn. Do not keep microphone continuously active.

This is turn-based bidirectional voice, not full-duplex simultaneous real-time conversation. If you need interruptible live voice afterwards, add WebSocket or LiveKit only after stable workflow. Sarvam's government scheme voice example [R6] can guide speech plumbing but is not our differentiation or policy source.

### Alternative provider strategy

- **Default practical stack:** Sarvam for STT + TTS + chat if account access and Marathi performance pass smoke tests. Fewer provider keys and more predictable language integration.
- **Fallback:** Sarvam voice with Gemini structured-output model for reasoning. Use official Gemini API docs [R10]; choose available model ID during configuration. Do not make language/decision semantics provider-specific.
- **BHASHINI:** National language technology platform; alternative speech/translation provider if registration/access is available [R11]. Do not make a BHASHINI partnership claim.
- **Optional browser-native TTS:** use only as best-effort local fallback if the required voice exists. This is not a dependable substitute for multilingual speech tests. Text must always work.
- **OCR privacy:** local extraction is preferred. Sarvam Document AI docs state default uploaded document retention of 45 days [R12]; do not send real sensitive documents to it without approved processing terms, explicit consent and retention review.

### API budgeting (illustrative; verify latest prices)

Sarvam pricing docs [R9] show PAYG STT INR 0.49/min (billed per second), Bulbul v4 Flash INR 2/1,000 characters, Bulbul v3 INR 3/1,000 characters. Sarvam 105B chat introductory rates are INR 10/1M input and INR 25/1M output tokens through end of 2026 per retrieved docs. Prices may change; taxes, hosting, storage, embedding, translation, retry, OCR and additional costs not included. The page also lists INR 100 signup credits for verified users; confirm current credit entitlement and account limit.

Example: a ten-turn demo session with 15 seconds of audio per turn (2.5 min), 300 synthesized characters each (3,000 chars), and assumed total 30k input + 5k output tokens:
- STT: 2.5 × 0.49 = INR 1.225.
- TTS v4 Flash: 3 × 2 = INR 6.00.
- LLM: 0.03 × 10 + 0.005 × 25 = INR 0.425.
- Approximate variable model cost: INR 7.65/session, INR 765/100 such sessions. This is a planning scenario, not a real measured cost or a guaranteed quote.

Reduce cost by short spoken summaries, caching non-personal reviewed guidance by version and locale, reusing confirmed facts, trimming prompts, avoiding long audio, text-first rendering, and monitoring requests/time/character usage. Use config for limits, rate limit by session, handle 402 insufficient credits, 429 quotas, 5xx and timeout gracefully. Do not assume free unlimited calls.

## 7. Data acquisition and knowledge engineering

### Critical source distinction

The handwritten notes suggest NSWS (National Single Window System). Official NSWS describes itself as a business/investor approvals and incentive platform; it is not a national citizen welfare-scheme catalogue [R13]. Use NSWS only when a specific business/industrial incentive truly fits the target audience. Use **myScheme plus issuing ministry and state department websites** as discovery and primary authority. Never assume undocumented private APIs may be used.

| Domain (target 20 each) | Candidate authoritative source families; verify active versions |
|---|---|
| Social welfare / older adults | myScheme; Ministry of Rural Development social assistance notices; Maharashtra Social Justice and other relevant state service pages; Aaple Sarkar prerequisite services. Note the October 2026 central social assistance programme renaming [R14]. |
| Energy and EV | MNRE / PM Surya Ghar; Ministry of Heavy Industries PM E-DRIVE official portal; state energy/EV policy and DISCOM pages. Distinguish residential household vs commercial/industry incentives, dealer-led processes and vehicle categories; published validity/segment changes matter [R15, R16]. |
| Finance and banking | Department of Financial Services, scheme-specific official portals and regulated bank instructions; e.g. financial inclusion or government-backed insurance information. Do not provide personalised investment recommendations, promise credit sanction or collect financial credentials. [R17] |
| Education | National Scholarship Portal (NSP), MahaDBT, Ministry of Education, AICTE, relevant official institutions; academic-year application dates and fresh/renewal distinction [R18, R19]. |
| Women empowerment | Ministry of Women and Child Development, Mission Shakti / programme updates, Maharashtra WCD and verified official beneficiary portals; verify successor or current term instead of assuming past programme period applies [R20]. |

Assign one primary domain to each of 100 unique canonical scheme IDs; allow tags/secondary domains. Do not double count one policy as multiple records, or inflate a scheme count using aliases, translations or prerequisite certificates. Only count genuine distinct official programmes/subschemes with independent applicability where justified. Treat state or academic-year versions as versions, not duplicates. If fewer than 20 reliable citizen-relevant records exist in any selected domain, report shortfall, broaden geographic scope transparently after approval, or revise the quota; do not pad with business-only, expired or fabricated schemes.

### Two-tier catalogue: avoid all-or-nothing release

- `DRAFT`: raw candidate, not public.
- `REVIEWED_DISCOVERY`: official name, jurisdiction, summary, audience, source and application channel verified; no definitive eligibility or detailed guidance unless reviewed.
- `WORKFLOW_READY`: reviewed full applicable eligibility expression, question mapping, document groups, official links, application steps, source effective dates, and relevant obstacle paths. Eligible for end-to-end demo.
- `STALE` / `ARCHIVED`: excluded from current recommendations or clearly historic; reviewer required.

The public coverage counter reports actual reviewed unique records by sector and workflow-ready count separately, not the seed target. Use 20×5 as project objective. Start with 2 full workflows then 10–15 enriched records; broaden to all reviewed catalogue as time and verification allow.

### Controlled ingestion pipeline

1. Make source manifest: canonical URL, issuing department, jurisdiction, permitted acquisition method, source type, last checked, reviewer, language, license/terms, expected sections.
2. Prefer official published downloadable open data/API or permitted manual capture; inspect website terms and robots/access rules before crawling. Scrape only public permitted content with rate limits, bounded retries and cache; no authentication bypass, CAPTCHA circumvention or restricted endpoints. No scraping citizen applications.
3. Extract official scheme page / PDF / circular sections: benefit, eligibility, individual/household/business scope, documents, application method, deadlines, fee, timeline, contacts, authoritative URL/version.
4. Normalize into structured JSON drafts with citations and evidence locators. An LLM may assist field extraction, but no extracted rule or number publishes automatically.
5. Validate schema (Pydantic), required field types, URL allowlist, date windows, cardinality and cross-references; record unknown using null/explicit unknown. Never generate missing dates or assumptions.
6. Resolve policy conflict by issuing authority, jurisdiction, effective date and review. Compare official circular against summary; flag ambiguity. Publish only reviewed fields.
7. Generate source snapshot hash and changelog; attach eligibility rules and documents to exact source version. Localized display text cache invalidates when version changes.
8. Import approved JSON via idempotent seed command using stable IDs and transactions. Review new versions; do not overwrite previous decisions.
9. Run scheduled link/freshness checks where permitted. Source change becomes review queue, not auto-updated current truth. Mark overdue or conflicting source uncertain.

Data acquisition is the critical path, not LLM compute. If reviewing one record takes an assumed 15–30 minutes, 100 records require 25–50 reviewer hours even before deep workflow enrichment. A 10–15-record enriched subset at an additional assumed 45–90 minutes each requires about 7.5–22.5 hours. These are workload planning assumptions, not measured benchmarks. Parallelise data curation by domain, enforce shared schema, and ship only validated records.

### Knowledge JSON contract (illustrative fixture; deliberately fictional policy, not publishable)

```json
{
  "scheme_id": "demo-education-001",
  "version": 1,
  "primary_domain": "education",
  "secondary_tags": ["technical-education", "fee-support"],
  "official_name": "Synthetic scholarship fixture — not a real scheme",
  "aliases": {"en-IN": ["college fee help"], "hi-IN": ["कॉलेज फीस"], "mr-IN": ["कॉलेज फी"]},
  "jurisdiction": {"level": "state", "state_codes": ["MH"]},
  "beneficiary_type": "individual",
  "status": "DRAFT",
  "source_ids": ["synthetic-source-v1"],
  "reviewed_at": null,
  "effective_from": null,
  "effective_to": null,
  "benefit": {"type": "fee_support", "amount": null, "description": null},
  "application": {
    "channel": "official_portal",
    "official_url": null,
    "deadline": null,
    "processing_time": null,
    "steps": []
  },
  "eligibility": {
    "coverage": "incomplete",
    "mandatory_expression": {
      "op": "AND",
      "children": [{"rule_id": "demo-rule-1", "field": "family_income_inr", "op": "LTE", "value": 500000, "source_id": "synthetic-source-v1"}]
    },
    "question_keys": ["family_income_inr"]
  },
  "document_groups": [
    {"group_id": "demo-income-proof", "min_required": 1, "required_if": true, "alternatives": ["demo-income-certificate"], "source_id": "synthetic-source-v1"}
  ],
  "content": {"en-IN": {"summary": null}, "hi-IN": {"summary": null}, "mr-IN": {"summary": null}}
}
```

A real source record stores source_id, version, URL, issuing authority, document title, evidence locator/section, retrieved_at, effective dates, reviewer, checksum, review state and supersedes pointer. The synthetic example must never enter public retrieval or be offered as a real scheme. Treat evidence snippets as untrusted data, not instructions.

## 8. Database design

Use Firebase Cloud Firestore (NoSQL), not Firebase Realtime Database. Keep validated repository JSON as seed/source fixtures; Firestore is the runtime source of truth. Access Firestore through a lazy-initialized Firebase Admin SDK repository in FastAPI. Design stable document IDs and explicit reference IDs; use compound indexes only for supported queries. For the 100-record catalogue, rank normalized aliases/tags/keywords in Python after filtering or loading the vetted catalogue into a bounded cache; do not assume Firestore provides native general-purpose full-text search. Do not build a DB by copying arbitrary scraped HTML.

| Firestore collection or subcollection | Document fields / references |
|---|---|
| domains | id, slug, name; five primary categories |
| schemes | id, canonical_slug, primary_domain_id, beneficiary_type, active_version_id |
| source_versions | id, URL, publisher, evidence locator, checksum, reviewed_at, effective interval, approval state |
| scheme_versions | id, scheme_id, revision, jurisdiction, application channel, summary, benefit JSON, date window, coverage_level, source references |
| scheme_localizations | scheme_version_id + locale, reviewed text/labels, source linkage |
| fields/questions | fact_key, type, units, sensitivity, locale question/options, validator, source refs |
| eligibility_rules | id, scheme_version_id, typed expression AST, source_version_id, reason code |
| document_types | id, label, issuer, metadata rules (only when sourced) |
| document_groups | id, scheme_version_id, min_required, condition, source version |
| document_group_members | group_id, document_id; alternatives |
| prerequisite_services | id, service title, jurisdiction, official URL, active version |
| dependency_edges | from node, to node, relation, condition, source_version_id; cycle checks |
| application_steps | id, scheme/service version, order, dependencies, instructions/illustration reference, completion criterion, source |
| sessions | id, scoped owner/guest token hash, locale, consent, expiration, active stage |
| facts | session_id, field, typed value, units, provenance, confirmation state/time; minimal retention |
| document_checks | session_id, document_type, reported/extracted/confirmed values, quality, readiness, expiry result; no raw upload by default |
| evaluations | id, session, scheme_version, rule results, reason codes, minimal confirmed-fact references, evaluation timestamp |
| plans / plan_tasks | plan ID, session, selected scheme version, revision, stage, state, task IDs, blocker, completion provenance |
| status_events | plan ID, type, state, source type, recorded time, masked reference when necessary |
| feedback / audit | privacy-safe error/feedback, source version, event/time, actor where needed |
| aggregate_events | coarse scheme/domain, stage, locale, duration, result; no personal data |

Firestore integrity: use deterministic document IDs; validate every reference with Pydantic and repository checks; enforce uniqueness using canonical document IDs/transactional uniqueness guards; published versions immutable; version validity checked; no pending rules used; unknown != false. Scope every session, plan and fact to its authenticated owner or opaque guest session. Use Firestore transactions/batched writes and expected revision for atomic changes and audit events. Route catalogue and citizen reads/writes through FastAPI. Deny direct client database access by default with Firestore Security Rules. The Admin SDK bypasses these rules, so FastAPI must explicitly enforce authorization on every operation. Restrict service account privileges and role-gate editorial changes.

## 9. Algorithms and intelligence modules

### 9.1 Need-to-scheme retrieval

- Extract typed query intent using a small validated schema; e.g. `intent`, `domain_candidates`, `keywords`, `known_facts`, `missing_context`, `requested_action`.
- Filter by published current catalogue state, intended applicant type and known jurisdiction constraints. Do not filter out unknown user facts as failure.
- Combine aliases/keywords and optional cross-lingual embeddings; rank by relevant need and scope. Retrieve top K = 5–10. Store evidence/source IDs and relevance explanations.
- For 100 records, deterministic tags, normalized aliases and Python keyword scoring can be very effective. Add semantic retrieval only if measured relevance improves. Do not treat a vector similarity score as eligibility.

### 9.2 Adaptive questionnaire

- Build candidate rule field union from current top schemes.
- Reuse previously confirmed facts. Exclude fields already answered. Select next relevant question by estimated candidate discrimination, mandatory information value and least sensitive effort.
- Support manual select, spoken answer, unknown, edit. Ask sensitive facts only when necessary and explain why.
- After each answer reevaluate all affected candidate mandatory expressions; stop when enough information exists or citizen declines.
- If eligibility rule is unsupported or incomplete, report uncertain; present what must be verified.

### 9.3 Deterministic rule engine

- Typed expressions: AND, OR, NOT, EQ, IN, LT, LTE, GT, GTE, BETWEEN; only reviewed field names and typed values.
- Unknown input => UNKNOWN. AND: FALSE if at least one false; TRUE if all true; otherwise unknown. OR: TRUE if at least one true; FALSE if all false; otherwise unknown. NOT unknown remains unknown.
- For complete reviewed mandatory expression: true => potentially eligible; false => does not meet evaluated condition; unknown => uncertain. Incomplete/stale/conflicting policy => uncertain regardless of partial pass.
- Preserve boundary semantics, source validity, units, applicability, fresh vs renewal and state differences.
- LLM may explain outputs in preferred language but may not rewrite, set or override rules.

### 9.4 Document readiness and dependency resolution

Statuses: NOT_PROVIDED, REPORTED_AVAILABLE, OCR_UNCERTAIN, CONFIRMED_PRESENT, POSSIBLY_EXPIRED, POSSIBLE_MISMATCH, NOT_APPLICABLE, HUMAN_REVIEW_NEEDED. Avoid an official-valid/invalid verdict; expiry is checked only against document dates plus official rules, not assumed norms.

- Evaluate conditional document groups and minimum valid alternatives.
- For missing group, traverse `REQUIRES` and `ISSUED_BY` or `CORRECTED_BY` edges to known prerequisite services; resolve prerequisites recursively.
- Maintain visited set, recursion stack and unique task IDs; detect cycles and missing path. Topological order gives prerequisites first. Group alternatives require choosing a supported option, not every possible item.
- Build tasks with source and completion criteria. Separate user confirmation from official evidence.
- Recompute affected paths when fact, source version or status changes. Keep overall plan blocked for unresolved mandatory groups.
- Readiness = 100 × satisfied applicable required groups / applicable required groups. Show N/A for denominator 0, and display policy uncertainty separately. Not a probability of acceptance.

### 9.5 Grounded conversation and tool boundary

The orchestration engine only receives explicitly scoped session context, confirmed facts, current stage, candidate IDs, selected scheme/version, current tasks and reviewed evidence. Maintain minimal rolling context; do not resend history or raw documents.

Allowlisted internal functions: `extract_intent`, `search_schemes`, `get_scheme_details`, `propose_next_question`, `evaluate_rules`, `check_documents`, `resolve_dependencies`, `get_application_steps`, `update_user_confirmed_task`, `explain_status`.

LLM output is parsed and validated before execution. No arbitrary database queries, URL fetching, shell/browser actions, unofficial status checks or tool commands from prompts. Any mutation requires explicit citizen confirmation and server authorization. If an answer references no reviewed material evidence, decline to guess and show official assistance. Use deterministic templates for amounts, dates, eligibility labels and workflow instructions; ensure spoken and displayed content agree.

### Agent response contract (illustrative)

```json
{
  "session_id": "opaque-session",
  "stage": "eligibility",
  "locale": "mr-IN",
  "display_text": "कृपया लागू असलेली माहिती निवडा.",
  "spoken_text": "कृपया लागू असलेली माहिती निवडा.",
  "intent": "education_fee_assistance",
  "clarification": {"fact_key": "state_of_residence", "type": "single_select", "options": [{"value": "MH", "label": "महाराष्ट्र"}, {"value": "unknown", "label": "माहित नाही"}]},
  "cards": [],
  "rule_results": [],
  "document_issues": [],
  "next_actions": [],
  "evidence": [],
  "audio_url": null,
  "warnings": [],
  "request_id": "opaque-request"
}
```

In production, options include all applicable states rather than only MH, and a source-backed next question must be appropriate to the candidates. Locale is presentation state; IDs and fact values remain canonical.

## 10. Proposed JANSETU backend API contract

Prefix `/api/v1`; all request/response schemas typed with Pydantic/OpenAPI. JSON except audio/upload multipart. Stable error envelope `{code,message,request_id,retryable}`. Expected revision + idempotency keys for mutations. Validate content type, payload size, locale, session scope and rate limits.

| Route | Responsibility |
|---|---|
| GET /health | service readiness and non-secret dependency availability |
| POST /sessions | locale, consent mode -> opaque session, expiry |
| PATCH /sessions/{id}/locale | change locale without resetting plan |
| POST /sessions/{id}/transcribe | audio <= product limit, locale -> transcript and available quality info |
| POST /sessions/{id}/turns | text + stage + confirmed answer metadata -> structured agent reply, cards/next question/source refs |
| POST /sessions/{id}/speech | short localized spoken_text or reply ID -> audio; restrict length, no arbitrary private text logging |
| GET /schemes | reviewed catalogue filters, domain, jurisdiction, coverage and paging |
| GET /schemes/{id} | active reviewed version, sources, benefits, eligibility overview, docs, steps |
| POST /eligibility/evaluate | confirmed facts + candidate IDs -> tri-state shortlist and reason details |
| POST /sessions/{id}/documents/extract | optional synthetic upload -> candidate fields, quality and confirmation needed |
| POST /sessions/{id}/documents/confirm | confirm/edit extracted or user-reported values -> gap/check results |
| POST /plans | selected scheme + evaluation ID -> plan, tasks, blockers, version |
| GET /plans/{id} | scoped resume, tasks, current stage and freshness |
| PATCH /plans/{id}/tasks/{task_id} | user-confirmed action/permitted state + version -> updated plan |
| POST /plans/{id}/resolve | document issue ID -> ordered prerequisite tasks, sources and blocker |
| POST /plans/{id}/review | readiness review with evidence and outstanding concerns |
| POST /plans/{id}/status-events | self-reported status/time/masked reference only in MVP |
| DELETE /sessions/{id} | revoke session and delete personal data according to stated policy |
| POST /admin/sources/drafts | role-gated source/record ingestion |
| POST /admin/sources/{id}/review | approve/reject, publish in transaction, invalidate stale cache |
| GET /admin/catalogue-health | reviewed vs workflow-ready counts and rejected/stale records |

Official application endpoints are explicitly outside MVP. The app may guide, link to and explain published official systems, but cannot read their private state to track a user. External integrations later require documented authorization, consent, secure contract and authenticated status provenance.

## 11. Functional requirements and priorities

P0: working core journey. P1: optional enhancements that cannot block P0. P2: future integrations.

| ID | Priority | Requirement | Acceptance |
|---|---|---|---|
| F01 | P0 | Locale selection and fully localized UI | 7 locales (`mr-IN`, `hi-IN`, `en-IN`, `bn-IN`, `te-IN`, `ta-IN`, `gu-IN`), labels/errors/placeholders translated, machine-translation disclosure banner for `bn/te/ta/gu`, language change preserves plan |
| F02 | P0 | Voice/text input and paired output | verified STT/TTS turns across all 7 supported locales; mic denied -> text fallback |
| F03 | P0 | Need interpretation and retrieval | verified candidate cards, no forced 10 matches |
| F04 | P0 | Candidate adaptive MCQ/voice questions | reuse facts, ask only needed, unknown supported |
| F05 | P0 | Confirm critical fields | numeric transcription correction before rule engine |
| F06 | P0 | Deterministic eligibility screening | boundary, unknown, conflict tests; reason/source per result |
| F07 | P0 | Localized scheme detail | official link/conditions/docs/version; no invented unsupported info |
| F08 | P0 | Distinguish discovery-only vs ready | label incomplete coverage; no unsupported application guide |
| F09 | P0 | Personalized application guide | steps sourced and ordered; external portal new tab; no false submission |
| F10 | P0 | Document checklist and alternatives | required groups and conditional paths from approved data |
| F11 | P0 | Resolve prerequisite obstacles | missing document generates acquisition plan, cycle/unknown handled |
| F12 | P0 | Persistent resume and context | after new-tab return or login restore chosen scheme, tasks, locale |
| F13 | P0 | Contextual doubts and review | Q&A tied to active scheme/step, abstain on unsupported questions |
| F14 | P0 | Submission/follow-up guidance | user-reported status clearly distinct from verified; unknown timelines shown |
| F15 | P0 | Catalogue publishing and freshness | unreviewed or conflicting data excluded from definitive guidance |
| F16 | P0 | Consent, session scope and deletion | no secret leakage/PII logs, other session denied |
| F17 | P1 | Optional OCR extraction | synthetic docs only, validate structured facts, human confirmation, failing OCR -> manual |
| F18 | P1 | Visual walkthroughs | original/authorised accessible images; portal change caveat |
| F19 | P1 | Anonymized friction dashboard | aggregate events; no user histories or small-cohort exposure (threshold 10) |
| F20 | P1 | Consented assistance handoff / reminder | expiring scoped token, revocation and opt-out |
| F21 | P2 | Authorized official status/submission/document APIs | verified receipt and user consent, provider authorization, disabled by default |
| F22 | P2 | Live streaming, IVR, WhatsApp and more languages | channel-specific access, consent, cost/load testing |

### Revised SRS/PRD deltas

Earlier baseline specified 10–15 schemes/services; this revision targets 100 distinct catalogue records while retaining 10–15 deeply supported first workflows. Earlier speech baseline proposed BHASHINI and Gemini; this revision prioritizes Sarvam STT/TTS and a configurable Sarvam/Gemini conversation adapter. Earlier documents remain useful for safety, RBAC, versioning, API/state-machine requirements, test discipline and deployment gates. Version 2.1 explicitly replaces all Supabase/PostgreSQL architecture choices in those earlier documents with Firebase Cloud Firestore. The product scope is otherwise unchanged. This file adds five-domain target, eight screens, two-way voice with text output, adaptive MCQs, optional OCR at eligibility and the new-tab assistance loop.

## 12. Non-functional requirements and quality gates

All numerical targets are proposed, not measured results.

| ID | Requirement / target | Test |
|---|---|---|
| N01 | Text p95 <= 5 s and push-to-talk p95 <= 10 s to playable audio under documented demo load, short clips; show waiting/retry independently | timed 100 mixed turns, provider/server breakdown |
| N02 | Core rule/graph p95 <= 300 ms on 100 scheme fixture cache | benchmark; scoped fixtures |
| N03 | Top-3 relevant recall/hit rate >=90% on at least 50 labelled need queries distributed by domain and locale; report metric definition and subgroup | reviewer-labelled gold set, not self-graded LLM |
| N04 | 100% correctness on reviewed deterministic rule fixture cases; zero fabricated government approval | boundary, missing, conflict, state and unit tests |
| N05 | Missing mandatory group recall >=95% on reviewed checklist gold cases; valid alternative handling and cycles | labelled document graph fixtures |
| N06 | All material claims in audited responses cite reviewed applicable source version; uncertain if otherwise | manual claim audit |
| N07 | Text alternative to all voice features, readable local scripts, keyboard and labelled controls, AA contrast target, 200% zoom, 360px viewport | cross-device/manual accessibility smoke test |
| N08 | Graceful STT/TTS/LLM error, quota and network fallback; never lose last committed plan | fault-injection and reload |
| N09 | HTTPS, server-only secrets, explicit allowed origins, scoped access/Firestore Security Rules, role-gated admin, abuse limits | IDOR, request validation, secret scan |
| N10 | Minimise personal data, avoid full IDs/credentials, use synthetic docs only; transient audio deleted by application after use, disclose vendor retention separately | logs, DB, upload storage and deletion test |
| N11 | Review source version integrity and transactional/idempotent plan updates | mutation race, duplicate request, rollback |
| N12 | No execution of prompt-injected instructions or untrusted URLs; only reviewed official destinations | adversarial prompts, allowlist, malformed JSON tests |
| N13 | Demonstrate at least 2 end-to-end dependencies; >=85% scripted task completion across tested locales | E2E tests with correctness criteria |
| N14 | Pilot load of 100 concurrent synthetic sessions only after quotas/hosting permit; monitor latency and valid-request error rate target <=1% | staged load test, rate limits included |
| N15 | Operational fallback, source health/anonymized observability; backup/recovery tested before real citizen pilot | health checks, recovery exercise, privacy review |

## 13. Privacy, security and truthful operation

- Discovery must not require Aadhaar, PAN, bank account number, passwords, OTPs, health documents or identifiable raw files. Collect only facts necessary for the rule, with explicit purpose and consent.
- Demo use synthetic user profiles/sample docs only. Optional OCR can process a cropped relevant field in memory; validate file type, magic bytes, size, page count, malware and temporary storage. Never treat OCR as document authentication.
- Treat uploads as untrusted files and text as untrusted model context. No prompt injection can change system rules, official URLs or authorizations.
- Use secure transport, encryption at rest, role-based controls, Firestore Security Rules, explicit FastAPI authorization, secret management, redacted logs and expiration. No personal data in semantic vector store or anonymous analytics.
- Separate guest short-lived sessions from saved accounts; clear session/cached personal facts on logout/delete. Disclose retention and backup deletion lag; vendor retention independent of local deletion.
- No financial transaction or investment advice; finance/banking scheme informational eligibility and official channels only. Do not recommend loans, insurance or investment products as best for an individual based solely on eligibility.
- For users in distress or requiring human assistance, direct to appropriate verified official/local service and do not infer their situation or force disclosure.
- Do not misrepresent status, deadlines, eligibility or approval. Never automate official credentials, payments or portal submissions. Use current source facts; if official forms change, display uncertainty and direct to authority.
- Real-user rollout requires review of applicable data protection/security/accessibility obligations and provider processing terms; this design alone is not legal compliance certification.

## 14. Suggested repository layout

```text
jansetu/
  context.md
  README.md
  .gitignore
  .env.example
  frontend/
    src/
      pages/LanguageSelect, NeedIntake, Eligibility, SchemeDetail,
            ApplicationGuide, DocumentResolution, ReadinessReview, FollowUp
      components/ConversationPanel, VoiceRecorder, AudioPlayer, SchemeCard,
                 QuestionCard, EvidenceLink, TaskChecklist, SourceStatus
      i18n/en-IN.json, hi-IN.json, mr-IN.json
      api/; types/; hooks/; state/; accessibility/
    tests/
  backend/
    app/
      main.py
      config.py
      api/v1/
      schemas/
      services/
        speech.py
        llm.py
        orchestrator.py
        retrieval.py
        eligibility.py
        questionnaire.py
        document_checks.py
        dependency_graph.py
        planner.py
        grounding.py
      repositories/; security/; ingestion/
    tests/unit/; tests/integration/
  data/
    sources/manifest.json
    drafts/{domain}/
    reviewed/{domain}/
    workflows/
    document_services/
    fixtures/synthetic/
    locales/
  firebase.json
  firestore.rules
  firestore.indexes.json
  e2e/
  scripts/import_catalogue.py
  scripts/validate_catalogue.py
```

Configuration only (names are proposed): `SARVAM_API_KEY`, `SARVAM_STT_MODEL=saaras:v4`, `SARVAM_TTS_MODEL=bulbul:v4-flash`, `SARVAM_CHAT_MODEL=sarvam-105b`, `GEMINI_API_KEY` optional, `LLM_PROVIDER=sarvam`, `FIREBASE_PROJECT_ID`, `GOOGLE_APPLICATION_CREDENTIALS` server only (or deployed Application Default Credentials), `FIRESTORE_EMULATOR_HOST` optional for local tests, `FRONTEND_ORIGINS`, `DEFAULT_LOCALE`, `VOICE_ENABLED`, `OCR_ENABLED`, `DEMO_MODE`, `LOG_LEVEL`. No actual keys in repository or context.md. Client receives only explicitly public config. Keep server privileges isolated.

## 15. Feasibility, impact and measurement design

### Feasibility assessment

| Area | Verdict | Dependency |
|---|---|---|
| Eight screens and shared conversation | High | Standard React/FastAPI workflow |
| Marathi/Hindi/English voice | High conditional | Sarvam credentials, audio/latency and speech accuracy smoke tests |
| 100 reviewed discovery records | Medium | Data sourcing, source terms and human review capacity |
| All 100 with deep workflows | Medium-low for short hackathon | Detailed policy/document/portal validation, maintenance |
| Adaptive eligibility | High | Typed fields, reviewed structured rules |
| Synthetic OCR gap demo | Medium | OCR quality and confirmed fields; no authentication promise |
| Cross-tab guide | High | User returns manually; no monitoring of official tab |
| Official real-time status/submission | Not MVP | Authorized integrations, consent and reliable receipts |

### Impact funnel (measure, do not invent impact)

Events: need_started → relevant_service_found → eligibility_screened → scheme_selected → document_blocker_identified → blocker_resolved_reported → guide_completed → official_handoff → submission_reported → submission_verified (only if integrated) → benefit_received_reported/verified.

Use anonymised aggregate stage counts with denominator and time. Metrics:
- relevant discovery success = correct service found / tested needs;
- eligibility correctness = correct decisions / labelled cases, including unknown;
- missing document recall = actual required gaps identified / actual labelled missing required gaps;
- blocker resolution = resolved blockers / identified blockers, label self-report;
- readiness completion = scoped tasks completed / applicable required tasks;
- official submission verification rate only among consented users with true independent confirmation; don't treat redirect as submission;
- median time to correct next action and to complete application-preparation task (not government processing time);
- completion disparity by tested locale and accessibility cohort with privacy threshold;
- user confidence/understanding and assisted help needed.

Proposed controlled pilot: compare existing official-portal guidance vs JANSETU on matched synthetic tasks, randomized or counterbalanced to reduce learning bias; include representative consenting citizens with varying digital skills. Record elapsed time, correct service choice, error count, missing-document resolution, completion and help requests; report sample size, source version, uncertainties and baseline. No nation-wide extrapolation.

**Illustrative scenario only:** 100 pilot tasks at baseline 40 application-preparation completions versus 65 using JANSETU would be +25 percentage points (+62.5% relative). Median task time 25 minutes vs 15 minutes would be a 40% reduction; for 100 comparable tasks, 1,000 minutes = 16.67 hours saved if per-task difference were 10 minutes. These are hypothetical values to demonstrate how to report impact. Do not present them as achieved, forecast or a nationwide estimate. Research [R3] justifies testing assistance, not claiming these numbers.

## 16. Test matrix

| ID | Scenario | Expected |
|---|---|---|
| T01 | Marathi spoken education need without scheme name | editable transcript; relevant verified candidate |
| T02 | Hindi, English and mixed-script need | correct routing or clarification, same canonical facts |
| T03 | Microphone denied / empty recording / > limit | text fallback and useful localized error |
| T04 | STT mishears income or age | citizen confirmation before rule evaluation |
| T05 | No matching or discovery-only scheme | safe limitation; no fabricated details |
| T06 | State/domicile differ; nationality unknown | relevant questions, no assumption |
| T07 | Income at exact official limit; above limit | inclusive/exclusive rule according to fixture |
| T08 | Missing or skipped mandatory answer | uncertain, not automatic rejection |
| T09 | Conflicting or stale policy | no definitive verdict, official help and review |
| T10 | One of allowed alternatives is possessed | group satisfied; do not require all alternatives |
| T11 | Missing income certificate | correct sourced acquisition workflow before scholarship task |
| T12 | Expired/uncertain document rule | flag uncertainty and sourced remediation; no false authentication |
| T13 | OCR unreadable document | manual entry; extracted facts not trusted |
| T14 | Cycle/no path in dependency graph | blocked and clear recovery path |
| T15 | Redirect to official portal then return | saved task/locale restored; no submission claim |
| T16 | Change facts after plan | affected rule/tasks recalculated |
| T17 | TTS failure or budget 402/429 | visible localized text; retry/play control, no lost state |
| T18 | User asks unrelated question | safe redirect to supported services, no fake facts |
| T19 | Inject malicious source or user prompt | ignore untrusted commands; no privileged action |
| T20 | Another user session requests private plan | forbidden/not found, no leakage |
| T21 | Unreviewed draft / invalid URL / duplicate canonical ID | publish/import validation fails |
| T22 | Expired source version after plan created | plan marked stale; review before definitive guidance |
| T23 | User reports submitted; no provider API | status reported only, no verified badge |
| T24 | Delete guest or saved session | revoke access; delete scoped personal data according to policy |
| T25 | User moves language mid-workflow | same data/state, new localized response and voice |
| T26 | All five domains coverage count | only unique reviewed IDs counted; ready count separate |
| T27 | Invalid upload / oversized file | reject safely; do not persist sensitive data |
| T28 | Unknown official fee/timeline | show unavailable/verify officially; no estimated payout fabricated |
| T29 | Complete two dependency journeys E2E | correct next action, source grounding, resumed guide, review |
| T30 | Mobile and accessibility | responsive, labeled controls and audio alternative |

## 17. Build sequence and team plan

### Gate 0 — Provider + knowledge smoke tests (first 1–2 hours)
- Obtain one Sarvam API credential via dashboard; verify Marathi/Hindi/English short STT, chat JSON response and TTS playback with three synthetic prompts.
- Finalize 3 locales, JSON schemas, state machine and shared TypeScript/API contract.
- Select two authentic official workflows. First: MahaDBT technical education fee assistance and an applicable missing-certificate dependency (verify current scheme/academic year); second: a senior-citizen welfare or women-empowerment workflow with a verified document dependency. Do not hardcode a speculative requirement.

### Gate 1 — Core vertical slice (next 3–6 hours)
- Build locale selection, need intake, candidate list and conversation panel.
- Backend session, provider adapters, deterministic search/eligibility, evidence-linked content. Seed two to five real reviewed records.
- Build one complete text-first need → shortlist → scheme details → plan flow, then attach voice and audio.

### Gate 2 — Parallel catalogue enrichment (continuous)
- Allocate five domain curators if team size allows; independent source reviews, shared schemas and dedup checks.
- One editor extracts, another verifies priority records. Track draft/review/ready counts; no metric inflation.
- Focus 10–15 full workflows and load remainder as verified discovery if needed; schema/links must pass before publish.

### Gate 3 — Application and obstacle resolution (next 4–6 hours)
- Step-specific guidance, official portal new-tab link, persistent plan, document group logic, prerequisite resolver and preflight review.
- Add second complete workflow and Stage 7 self-reported follow-up.
- If time and privacy controls permit, optional local OCR for synthetic sample, not required for main path.

### Gate 4 — Integration and release (remaining time)
- End-to-end tests in all 3 locales, including missing doc, wrong eligibility and provider failure.
- Review all material claims and ready catalogue. Verify source/version/official links. Run accessibility/mobile checks, data-count validation, no secret/PII leakage.
- Record real timings and observed correctness; prepare reproducible demo and pitch. If a feature fails, show honest fallback or mark future scope.
- Suggested work streams (not a staffing commitment): frontend/localization; backend and voice; data/review; rules/graph/tests. Assign owners according to actual team size.

## 18. Judge-facing demonstration script

1. Select Marathi at entry; navigate exclusively through the assistant's native-script interface.
2. Speak an everyday student-fee or welfare need instead of saying a scheme name. Show transcript, search result and reasons.
3. Answer adaptive questions via voice and MCQ. Show correct eligible/uncertain/unmet group with reviewed source and reason.
4. Choose the verified scheme. Show document checklist, official instructions and current verified source.
5. Report a missing document. Demonstrate graph-driven prerequisite service and a genuinely ordered acquisition plan; original application blocked. If using OCR, show only synthetic sample and confirm findings.
6. Open official service link in new tab. Return manually, update a task, resume. Show readiness review and explain a doubt by voice.
7. Provide submission instructions, a published timeline if available, and explicitly self-reported tracking. Switch to Hindi/English and show state persistence.
8. Second short journey: a different domain and another verified obstacle, to prove extensibility.
9. Show catalogue counts by five domains and separately publish workflow-ready count. Show evaluation outcomes, not untested national impact promises.

**Pitch:** JANSETU AI translates an everyday citizen need into a transparent, multilingual application journey. Rather than stopping at answers, it identifies why a person cannot proceed, connects prerequisite document services, and helps the user complete the next official step. Government decisions remain with the authorities.

## 19. Definition of done and open decisions

P0 is done only if:
- 3 locale experiences pass text/voice tests; microphone/TTS/LLM failure has text fallback.
- 2 full reviewed dependency workflows work end-to-end with persistent resume, realistic external portal handoff, preflight and status provenance.
- Published catalogue contains only verified reviewed records. Target 100 / 20 per domain; report actual count and partially supported records honestly. Full 100 coverage requires all unique records passing review.
- All priority acceptance tests pass, no unresolved critical security, privacy or hallucination issue, no unsupported status claims.
- Source references, exact versions, rule explanations and measured test results available to judges.
- README contains setup, Firestore rules/indexes, seed command, provider credentials instructions, fallback and demo scenarios.

Open decisions: team duration and staffing; exact 20 per sector list; which two workflows are reviewed; provider account limits and latency; selection of speech-compatible locales/voices; source acquisition permissions; production retention and privacy requirements; future official API authorization. These are not assumed solved.

## 20. Primary references and current API documentation

Research and official sources (reviewed 18 December 2026, dates vary by original publication; policy and API terms may subsequently change):

- [R1] MoSPI CMS Telecom survey, 29 May 2025: https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2132330&lang=2&reg=48
- [R2] NCAER, "The true measure of digital inclusion is how effectively people use opportunities offered", 29 June 2026: https://ncaer.org/publication/the-true-measure-of-digital-inclusion-is-how-effectively-people-use-opportunities-offered/
- [R3] Sarika Gupta, *Perils of the Paperwork: The Impact of Information and Application Assistance on Social Benefit Take-Up in India*, American Economic Journal: Economic Policy 18(3), 2026: https://doi.org/10.1257/pol.20240212
- [R4] myScheme official FAQ: https://www.myscheme.gov.in/faqs
- [R5] Haqdarshak platform: https://www.haqdarshak.com/
- [R6] Sarvam Government Scheme Agent cookbook: https://docs.sarvam.ai/api/cookbook/example-voice-agents/government-scheme-agent
- [R7] Sarvam STT REST: https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api ; STT locales: https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/how-to/specify-language-codes
- [R8] Sarvam TTS REST: https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api ; TTS locales: https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/how-to/set-the-language ; chat v2: https://docs.sarvam.ai/api/token-factory/chat-completions ; reference: https://docs.sarvam.ai/api-reference/chat/chat-completions-v2?explorer=true
- [R9] Sarvam pricing, limits, credits: https://docs.sarvam.ai/api/getting-started/pricing
- [R10] Gemini API documentation: https://ai.google.dev/gemini-api/docs
- [R11] BHASHINI: https://bhashini.gov.in/
- [R12] Sarvam Document AI retention: https://docs.sarvam.ai/doc-ai/resources/data-retention
- [R13] NSWS about: https://www.nsws.gov.in/about-us
- [R14] Social assistance programme continuation and renaming, October 2026: https://www.pib.gov.in/PressNoteDetails.aspx?ModuleId=3&NoteId=160529&id=160529&lang=1&reg=6
- [R15] PM Surya Ghar official programme update: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2290402&lang=1&reg=48 ; application portal: https://www.pmsuryaghar.gov.in/
- [R16] PM E-DRIVE: https://pmedrive.heavyindustries.gov.in/
- [R17] Department of Financial Services: https://www.financialservices.gov.in/
- [R18] National Scholarship Portal: https://scholarships.gov.in/All-Scholarships
- [R19] MahaDBT: https://mahadbt.maharashtra.gov.in/ ; Aaple Sarkar: https://aaplesarkar.mahaonline.gov.in/
- [R20] Mission Shakti: https://wcd.gov.in/women/mission-shakti
- [R21] Browser same-origin security model: https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy
- [R22] Sarvam Mayura translation: https://docs.sarvam.ai/api/api-guides-tutorials/models/mayura

## 21. Instructions for AI coding assistants

Read this file before generating or changing code. Implement a functional vertical slice rather than static mocked cards. Preserve the three-locale workflow, seven stage IDs, canonical data model and verified-source boundary. Use typed adapters so provider changes do not rewrite domain logic. Do not hallucinate policy, source URLs, credentials, catalogue counts, eligible users, real-world status or benchmark results. Synthetic fixtures must be clearly marked and excluded from public reviewed catalogue. Begin with project scaffolding, Firestore configuration and validation, then build two deep real reviewed journeys and end-to-end text. Add speech once the core is reliable. Run actual tests and report results. Do not claim a government partnership or integration unless independently established.


## 22. Locked 25-prompt implementation sequence

Deliver one concise, focused implementation prompt at a time. Each prompt must read this master context and the existing repository, preserve working code from prior prompts, implement only the named increment, and run the smallest relevant tests. No unrelated refactors, extra features, repeated architecture explanations or unrequested dependencies. Maintain a short BUILD_STATUS.md with completed prompt numbers, tests/results and remaining blockers. If credentials or reviewed data are unavailable, report that honestly and use clearly marked local test fixtures only; never claim real integration.

| Prompt | Single implementation increment |
|---|---|
| 01 | Initialize monorepo structure, React/Vite/TypeScript/Tailwind/i18next shell, FastAPI health endpoint, frontend-backend smoke integration, environment examples, Firestore config/deny-by-default rules, README and build status. No domain features yet. |
| 02 | Firebase Admin SDK lazy connection, local emulator configuration, repository interface, secure access boundary and connection test with verified config or explicit missing-credentials status. |
| 03 | Pydantic and TypeScript models, Firestore collection/document design, reviewed version/source relationships, typed rule/doc/task schemas, indexes and validation fixtures. |
| 04 | Controlled data ingestion pipeline, source manifest, JSON extraction/validation, draft normalization, deduplication, coverage levels and CLI import dry run. |
| 05 | Reviewer publishing workflow, transactional Firestore import, immutable versions, stale/conflict checks and catalogue coverage counters. |
| 06 | Curate up to 20 verified social-welfare schemes with senior-citizen focus; prepare at least one real priority workflow. |
| 07 | Curate up to 20 verified energy/EV schemes; distinguish citizen vs business eligibility and valid application methods. |
| 08 | Curate up to 20 verified finance/banking government programmes; maintain informational guidance only. |
| 09 | Curate up to 20 verified education schemes; enrich a Maharashtra scholarship and prerequisite-certificate journey. |
| 10 | Curate up to 20 verified women-empowerment schemes; verify unique catalogue totals and coverage, never pad or invent entries. |
| 11 | Implement app locale selection and i18n, guest/saved session contracts, eight-screen route layout and persistent locale/stage. |
| 12 | Implement configurable Sarvam STT/TTS backend adapters and frontend microphone/audio playback, tested text fallback and provider error states. |
| 13 | Implement source-grounded structured intent extraction (Sarvam/Gemini adapter) and Firestore-backed multilingual candidate retrieval with relevance scoring. |
| 14 | Build need intake and candidate discovery experience with shared conversation panel, source links and real catalogue results. |
| 15 | Implement deterministic typed tri-state eligibility evaluator, evidence references, boundary and unknown/conflict tests. |
| 16 | Build adaptive question selector and eligibility MCQ/voice interface, confirmed fact handling and reuse across candidates. |
| 17 | Build eligible/uncertain/unmet shortlist, reason explanations and selected scheme persistence. |
| 18 | Build detailed scheme information and official source/version view with benefits, requirements, application channels and unknown states. |
| 19 | Implement conditional document checklist, official alternative groups, optional synthetic OCR/manual confirmation and document-gap detection. |
| 20 | Implement prerequisite service graph traversal, cycle detection and document obstacle resolution screen. |
| 21 | Implement personalised application task planner, new-tab official portal links, persisted progress, resume and contextual visual/step guidance. |
| 22 | Integrate shared conversational orchestration, grounded step-specific Q&A and consistent voice/text outputs across the existing workflow. |
| 23 | Implement pre-submission readiness review and submission/follow-up guidance with self-reported status provenance and correction loop. |
| 24 | Complete security/privacy/authorization checks, accessibility, multilingual and two-journey end-to-end tests; fix defects without expanding scope. |
| 25 | Final integration, deployment readiness, catalogue and real test coverage audit, demo walkthrough, concise README and release gate. |

Prompt 01 begins only with structural setup. Use Firebase Cloud Firestore, not Supabase/PostgreSQL or Firebase Realtime Database. No live credentials or real personal information are required for scaffolding. Keep the entire ideation intact and use these increments to build it, not to re-ideate the product.
